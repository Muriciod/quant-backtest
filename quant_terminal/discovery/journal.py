"""Una cadena de transacciones por campaña. Los detalles se cargan a pedido."""
from contextlib import closing, nullcontext
import csv
from datetime import UTC, datetime
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
from uuid import uuid4
from zipfile import ZipFile, ZIP_DEFLATED
import zlib

from .config import canonical, digest
from .resources import MIB, RESERVE

INVALID = "El diario de investigación no supera la comprobación de integridad."
SEALED = ("completed", "cancelled", "failed", "limited")
SCHEMA = """
CREATE TABLE events (
    seq INTEGER PRIMARY KEY, slot TEXT UNIQUE, event TEXT NOT NULL, payload BLOB,
    hash TEXT NOT NULL
);
CREATE TRIGGER no_update BEFORE UPDATE ON events
BEGIN SELECT raise(ABORT, 'Diario de solo anexado'); END;
CREATE TRIGGER no_delete BEFORE DELETE ON events
BEGIN SELECT raise(ABORT, 'Diario de solo anexado'); END;
"""


class Limit(Exception):
    pass


def location(root):
    if (not root.is_absolute() or root.anchor.startswith("\\\\")
            or any(p.casefold().startswith("onedrive") or p.casefold() in
                   {".git", "market-data", "datasets", "2025"} for p in root.parts)
            or any(root.is_relative_to(Path(v)) for k, v in os.environ.items()
                   if k.lower().startswith("onedrive") and v and Path(v).is_absolute())
            or root.resolve() != root or any((p/".git").exists() for p in (root, *root.parents))):
        raise ValueError("El diario requiere una carpeta local fuera del proyecto, OneDrive y los datos originales.")
    return root


def _safe(path):
    if path.resolve() != path or path.is_symlink() or path.exists() and path.stat().st_nlink > 1:
        raise ValueError("Archivo de investigación redirigido.")
    return path


def _check_files(path):
    _safe(path)
    # SQLite crea y retira estos vecinos durante cada escritura. Una sola consulta sin seguir enlaces.
    for suffix in ("-journal","-wal","-shm"):
        try:
            info = Path(str(path)+suffix).lstat()
        except FileNotFoundError:
            continue
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink>1 or
                getattr(info,"st_file_attributes",0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError("Archivo de investigación redirigido.")


def _open(path):
    _check_files(path)
    db = sqlite3.connect(path.as_uri()+"?mode=rw", uri=True)
    db.execute("PRAGMA trusted_schema=OFF")
    db.execute("PRAGMA synchronous=FULL")
    return db


def acquire(root):
    """Un solo coordinador por perfil. SQLite libera el bloqueo si muere el proceso."""
    location(root).mkdir(exist_ok=True, parents=True)
    path = root/"owner.sqlite3"
    _check_files(path)
    db = sqlite3.connect(path, timeout=0, check_same_thread=False)
    try:
        db.execute("BEGIN IMMEDIATE")
    except sqlite3.OperationalError as exc:
        db.close()
        raise ValueError("Otra ventana está trabajando en este perfil.") from exc
    return db


def _decode(blob, expected):
    try:
        stream = zlib.decompressobj()
        raw = stream.decompress(blob, 32*MIB)
        if not stream.eof or stream.unused_data or sha256(raw).hexdigest() != expected:
            raise ValueError(INVALID)
        return json.loads(raw)
    except (ValueError, zlib.error, TypeError, RecursionError) as exc:
        raise ValueError(INVALID) from exc


def valid_id(sid):
    return type(sid) is str and bool(re.fullmatch("[a-f0-9]{32}", sid))


def ids(root):
    return [p.stem for p in location(root).glob("*.sqlite3") if valid_id(p.stem)]


class Journal:
    def __init__(self, root, sid):
        if not valid_id(sid):
            raise ValueError("Identificador de investigación inválido.")
        self.id = sid
        self.path = location(root)/(sid+".sqlite3")
        self.events = []
        self.slots = {}
        self.head = sid

    @property
    def meta(self):
        return self.events[0]["meta"]

    @property
    def quota(self):
        return self.meta["budget"]["storage"] * MIB

    @classmethod
    def create(cls, root, meta):
        log = cls(root, uuid4().hex)
        log.path.parent.mkdir(exist_ok=True, parents=True)
        # El historial solo reconoce diarios con cabecera y primer evento confirmados.
        final = log.path
        if final.exists() or final.is_symlink():
            raise FileExistsError(final)
        log.path = final.with_suffix(".part")
        log.path.touch(exist_ok=False)
        with closing(_open(log.path)) as db:
            db.executescript(SCHEMA)
        log.append("created", meta=meta)
        log.path = log.path.rename(final)
        return log

    def _record(self, event, head):
        if "key" in event:
            self.slots[event["key"]] = event
        self.events.append(event)
        self.head = head

    def append(self, kind, *, key=None, detail=None, transaction=None, **fields):
        if (self.events and self.events[-1]["kind"] in SEALED or key is not None and
                (key in self.slots or not re.fullmatch("[a-z0-9-]{1,24}", key))):
            raise ValueError("Campaña cerrada o registro duplicado.")
        seq = len(self.events)+1
        event = dict(seq=seq, kind=kind, at=datetime.now(UTC).isoformat(), **fields)
        payload = None
        if key is not None:
            event["key"] = key
        if detail is not None:
            raw = canonical(detail).encode()
            if len(raw) >= 32*MIB:
                raise Limit("El detalle excede el límite por ensayo.")
            event["sha"] = sha256(raw).hexdigest()
            payload = zlib.compress(raw, 3)
        if self.events and kind not in SEALED + ("paused",) and (
                self.path.stat().st_size + len(payload or b"") + 256*1024 > self.quota):
            raise Limit("Se alcanzó el límite de almacenamiento del diario.")
        head = digest([self.head, event])
        with (closing(_open(self.path)) if transaction is None else nullcontext(transaction)) as db, db:
            if transaction is None:
                db.execute("BEGIN IMMEDIATE")
            last = db.execute("SELECT seq,hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
            if last != ((seq-1, self.head) if seq > 1 else None):
                raise ValueError("Otra sesión modificó la investigación.")
            db.execute("INSERT INTO events VALUES(?,?,?,?,?)", (seq, key, canonical(event), payload, head))
        self._record(event, head)
        return event

    @classmethod
    def load(cls, root, sid, verify=False):
        log = cls(root, sid)
        if not log.path.is_file():
            raise ValueError("Investigación inexistente.")
        extra = ",payload" if verify else ""
        with closing(_open(log.path)) as db:
            for seq, key, raw, head, *blob in db.execute(
                    f"SELECT seq,slot,event,hash{extra} FROM events ORDER BY seq"):
                event = json.loads(raw)
                if (type(event) is not dict or seq != len(log.events)+1 or event.get("seq") != seq
                        or key != event.get("key") or head != digest([log.head, event])
                        or key is not None and not re.fullmatch("[a-z0-9-]{1,24}", key)):
                    raise ValueError(INVALID)
                if verify and ("sha" in event or blob[0] is not None):
                    _decode(blob[0], event.get("sha"))
                log._record(event, head)
        if not log.events or log.events[0].get("kind") != "created":
            raise ValueError(INVALID)
        return log

    def detail(self, key):
        if type(key) is not str or "sha" not in self.slots.get(key, {}):
            raise ValueError("Detalle no disponible.")
        with closing(_open(self.path)) as db:
            row = db.execute("SELECT payload FROM events WHERE slot=?", (key,)).fetchone()
            if not row:
                raise ValueError(INVALID)
            return _decode(row[0], self.slots[key]["sha"])

    @property
    def result_hash(self):
        return digest({k: e["sha"] for k, e in self.slots.items() if e["kind"] == "finished"})

    def export(self):
        from .futures.contract import BUDGET, applies
        config = self.meta.get("config", {})
        adaptive = config.get("source") in ("asd03", "fictitious")
        if (adaptive or applies(config)) and self.events[-1]["kind"] != "completed":
            raise ValueError("Los exteriores se mantienen cerrados hasta finalizar.")
        folder = self.path.parent
        prior = sum(p.stat().st_size for p in folder.glob(self.id+".*"))
        reserve = BUDGET["reserve_mib"] if config.get("source") == "asd02" else RESERVE
        quota = self.quota
        if adaptive:
            from .adaptive.contract import BUDGET as night
            reserve, quota = night["reserve_mib"], night["output_mib"]*MIB
        allowance = min(quota-prior, shutil.disk_usage(folder).free-reserve*MIB)
        if allowance < 128*1024:
            raise Limit("No queda presupuesto para otra exportación.")
        output = folder/f"{self.id}.{uuid4().hex[:8]}.zip"
        partial = output.with_suffix(".part")
        with partial.open("xb") as stream:
            try:
                with ZipFile(stream, "w", ZIP_DEFLATED, compresslevel=6) as archive:
                    self._write(archive, stream, allowance)
                if stream.tell() > allowance:
                    raise Limit("El informe supera el presupuesto de disco.")
            except BaseException:
                stream.close()
                partial.unlink(missing_ok=True)
                raise
        partial.rename(output)
        return dict(path=str(output), bytes=output.stat().st_size, result_hash=self.result_hash)

    def _write(self, archive, stream, allowance):
        if self.meta.get("config", {}).get("source") in ("asd03", "fictitious"):
            from .adaptive.report import export
            return export(self, archive, stream, allowance)
        manifest = dict(id=self.id, chain=self.head, result_hash=self.result_hash, events=self.events,
                        phase="Exploración y validación interna. Confirmación bloqueada.")
        archive.writestr("experiment.json", canonical(manifest))
        buf = StringIO()
        writer = csv.writer(buf)
        fields = ("gross", "net", "adverse", "excess", "costs", "count", "drawdown", "sharpe", "stability")
        writer.writerow(["id", "fold", "stage", "rule", "model", "state", "score", *fields])
        for key, event in self.slots.items():
            if "sha" not in event:
                continue
            value = self.detail(key)
            if event["kind"] == "finished":
                rule = value["rule"] or {}
                writer.writerow([key, value["fold"]+1, value["stage"], rule.get("number"), rule.get("model"),
                                 value.get("joint_state", value["state"]), value["score"],
                                 *(value["metrics"][k] for k in fields)])
            raw = canonical(value)
            if stream.tell()+len(raw.encode())+65536 > allowance:
                raise Limit("El informe supera el presupuesto de disco.")
            archive.writestr(key+".json", raw)
        archive.writestr("summary.csv", buf.getvalue().encode("utf-8-sig"))
        from .futures import contract, report
        if contract.applies(self.meta.get("config")):
            report.export(self, archive, stream, allowance)
