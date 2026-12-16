"""Diario local. Cada corte completo se inserta una sola vez con el hash del anterior."""
from contextlib import closing
import csv
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from threading import RLock
from uuid import uuid4
import zlib

from .market import ASSETS

GENESIS = bytes(32)
INVALID = "El diario no supera la comprobación de integridad."
READ = "SELECT seq,data,digest,deals,rejects,equity,drawdown,stamp,sealed FROM frames WHERE sid=?"
SCHEMA = """
CREATE TABLE IF NOT EXISTS frames (
    sid TEXT NOT NULL, seq INTEGER NOT NULL, data BLOB NOT NULL, digest BLOB NOT NULL,
    deals INTEGER, rejects INTEGER, equity REAL, drawdown REAL, stamp INTEGER, sealed INTEGER NOT NULL,
    PRIMARY KEY(sid, seq)
);
CREATE TRIGGER IF NOT EXISTS no_update BEFORE UPDATE ON frames
BEGIN SELECT raise(ABORT, 'Diario de solo anexado'); END;
CREATE TRIGGER IF NOT EXISTS no_delete BEFORE DELETE ON frames
BEGIN SELECT raise(ABORT, 'Diario de solo anexado'); END;
CREATE INDEX IF NOT EXISTS headers ON frames(seq) WHERE seq=0;
CREATE INDEX IF NOT EXISTS completed ON frames(sid,seq) WHERE deals>0;
CREATE INDEX IF NOT EXISTS rejected ON frames(sid,seq) WHERE rejects>0;
"""


def _encode(value):
    if isinstance(value, Decimal):
        return {"$": str(value)}
    raise TypeError("Valor no registrable.")


def _decode(value):
    return Decimal(value["$"]) if value.keys() == {"$"} else value


def _digest(sid, seq, previous, data):
    return sha256(sid.encode("ascii")+seq.to_bytes(8, "big")+previous+data).digest()


def _projection(frame):
    acct = frame["account"]
    return (len(frame["trades"]), sum(e["action"] == "REJECT" for e in frame["events"]),
            float(acct["equity"]), float(acct["drawdown"]), frame["time"],
            frame["state"] in ("stopped", "error"))


def _load(sid, seq, previous, data, digest, *projection):
    if digest != _digest(sid, seq, previous, data):
        raise ValueError(INVALID)
    try:
        frame = json.loads(zlib.decompress(data), object_hook=_decode)
    except (zlib.error, ValueError, ArithmeticError) as exc:
        raise ValueError(INVALID) from exc
    if frame["seq"] != seq or _projection(frame) != projection:
        raise ValueError(INVALID)
    return frame


def _key(sid, seq=0):
    if (type(sid) is not str or not re.fullmatch("[0-9a-f]{32}", sid)
            or type(seq) is not int or not 0 <= seq < 2**53):
        raise ValueError("Identificador de sesión o corte inválido.")


def _json(value):
    return json.dumps(value, default=str, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


class TradeJournal:
    def __init__(self, directory: Path):
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / "agent.sqlite3"
        self.lock = RLock()
        self.db = sqlite3.connect(self.path, check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.executescript(SCHEMA)

    def close(self):
        with self.lock:
            self.db.close()

    def append(self, sid, frame):
        seq = frame["seq"]
        _key(sid, seq)
        data = zlib.compress(json.dumps(frame, ensure_ascii=False, allow_nan=False, default=_encode,
                                        separators=(",", ":")).encode(), 3)
        with self.lock, self.db:
            head = self.db.execute("SELECT seq,digest,sealed FROM frames WHERE sid=? ORDER BY seq DESC LIMIT 1",
                                   (sid,)).fetchone()
            if head and head[2]:
                raise ValueError("La sesión ya está cerrada.")
            if seq != (head[0]+1 if head else 0):
                raise ValueError("Corte duplicado o intento de saltar registros.")
            digest = _digest(sid, seq, head[1] if head else GENESIS, data)
            self.db.execute("INSERT INTO frames VALUES (?,?,?,?,?,?,?,?,?,?)",
                            (sid, seq, data, digest, *_projection(frame)))
        return len(data)

    def read(self, sid, seq=None):
        _key(sid, 0 if seq is None else seq)
        with self.lock:
            row = (self.db.execute(READ+" ORDER BY seq DESC LIMIT 1", (sid,)) if seq is None else
                   self.db.execute(READ+" AND seq=?", (sid, seq))).fetchone()
            if row is None:
                raise ValueError("Sesión o corte no disponible.")
            n = row[0]
            previous = self.db.execute("SELECT digest FROM frames WHERE sid=? AND seq=?", (sid, n-1)).fetchone()
            if n and not previous:
                raise ValueError(INVALID)
        return _load(sid, n, previous[0] if n else GENESIS, *row[1:])

    def records(self, sid):
        _key(sid)
        with closing(sqlite3.connect(self.path)) as reader:
            previous, expected = GENESIS, 0
            for seq, data, digest, *projection in reader.execute(READ+" ORDER BY seq", (sid,)):
                if seq != expected:
                    raise ValueError(INVALID)
                yield _load(sid, seq, previous, data, digest, *projection)
                previous, expected = digest, expected+1
            if not expected:
                raise ValueError("Sesión no disponible.")

    def verify(self, sid):
        count = sum(1 for _ in self.records(sid))
        with self.lock:
            digest, = self.db.execute("SELECT digest FROM frames WHERE sid=? AND seq=?",
                                      (sid, count-1)).fetchone()
        return dict(frames=count, hash=digest.hex())

    def sessions(self, active=None, offset=0):
        if type(offset) is not int or not 0 <= offset < 2**31:
            raise ValueError("Página no disponible.")
        with self.lock:
            ids = self.db.execute("SELECT sid FROM frames WHERE seq=0 ORDER BY rowid DESC LIMIT 30 OFFSET ?",
                                  (offset,)).fetchall()
        result = []
        for sid, in ids:
            try:
                first, last = self.read(sid, 0), self.read(sid)
                result.append(dict(id=sid, created=first["created"], config=first["config"],
                                   model=first["model"], account=last["account"], state=last["state"],
                                   interrupted=sid != active and last["state"] != "stopped",
                                   seq=last["seq"]))
            except ValueError:
                result.append(dict(id=sid, damaged=True))
        return result

    def page(self, sid, kind="events", before=None):
        limit = 2**53-1 if before is None else before
        _key(sid, limit)
        where = {"events": "", "trades": " AND deals>0", "rejects": " AND rejects>0"}.get(kind)
        if where is None:
            raise ValueError("Vista de diario inválida.")
        with self.lock:
            seqs = self.db.execute("SELECT seq FROM frames WHERE sid=? AND seq<?"+where+
                                    " ORDER BY seq DESC LIMIT 13", (sid, limit)).fetchall()
        rows = []
        for seq, in seqs[:12]:
            f = self.read(sid, seq)
            key = "trades" if kind == "trades" else "events"
            for i in reversed(range(len(f[key]))):
                row = f[key][i]
                if kind != "rejects" or row["action"] == "REJECT":
                    rows.append(row | dict(seq=seq, index=i))
        return dict(rows=rows, before=seqs[11][0] if len(seqs) > 12 else None)

    def bars(self, sid, asset, seq, length=120):
        _key(sid, seq)
        if asset not in ASSETS or not 1 <= length <= 1800:
            raise ValueError("Gráfico fuera de cobertura.")
        rows = []
        for n in range(seq, -1, -1):
            frame = self.read(sid, n)
            if not n:
                rows.extend(reversed(frame["warmup"][asset]))
            elif frame["kind"] == "tick":
                rows.append(frame["contexts"][asset]["frames"]["1m"]["confirmed"])
            if len(rows) >= length:
                break
        return rows[:length][::-1]

    def detail(self, sid, seq, index, trade=False):
        _key(sid, seq)
        frame = self.read(sid, seq)
        rows = frame["trades" if trade else "events"]
        if type(index) is not int or not 0 <= index < len(rows) or type(trade) is not bool:
            raise ValueError("Registro no disponible.")
        item = rows[index]
        source = item.get("signal", seq)
        if not 0 <= source <= seq:
            raise ValueError(INVALID)
        decision = self.read(sid, source)
        asset = item.get("asset")
        ctx = decision["contexts"].get(asset)
        event = next((e for e in decision["events"] if asset and e.get("asset") == asset
                      and e["phase"] == "signal"), None) if source != seq or trade else item
        through = seq if trade else source
        length = min(1800, max(100, item.get("duration", 0)+24))
        bars = self.bars(sid, asset, through, length) if asset else []
        if trade:
            bars = [b for b in bars if b["t"] < item["closed"]]
        header = self.read(sid, 0)
        return dict(event=event or item, trade=item if trade else None, selected=item,
                    context=ctx, account=decision["account"], config=header["config"],
                    model=header["model"], bars=bars)

    def curve(self, sid, seq):
        _key(sid, seq)
        stride = max(1, (seq+999)//1000)
        with self.lock:
            return self.db.execute(
                "SELECT stamp,equity,drawdown FROM frames WHERE sid=? AND seq<=? AND (seq%?=0 OR seq=?) "
                "ORDER BY seq", (sid, seq, stride, seq)).fetchall()

    def export(self, sid, fmt):
        _key(sid)
        if fmt not in ("csv", "json"):
            raise ValueError("Elegí CSV o JSON.")
        folder = self.path.parent / "exportaciones"
        folder.mkdir(exist_ok=True)
        path = folder / f"demo-{sid}-{uuid4().hex[:10]}.{fmt}"
        tmp = path.with_suffix(".part")
        file = tmp.open("x", encoding="utf-8-sig" if fmt == "csv" else "utf8", newline="")
        try:
            with file:
                if fmt == "json":
                    file.write('{"session":'+_json(sid)+',"frames":[')
                    for frame in self.records(sid):
                        file.write(("," if frame["seq"] else "")+_json(frame))
                    file.write("]}")
                else:
                    _csv(file, sid, self.records(sid))
            tmp.rename(path)
        except Exception:
            tmp.unlink(missing_ok=True)
            raise
        return path


def _csv(file, sid, frames):
    writer = csv.writer(file)
    signals = {}
    writer.writerow(["session", "model", "version", "source", "interval", "seq", "index", "utc_ms",
                     "asset", "trade", "action", "phase", "code", "reason", "price", "costs", "risk",
                     "net", "duration", "signal_seq", "prediction", "estimate", "context", "config", "result"])
    for f in frames:
        if not f["seq"]:
            config, model = f["config"], f["model"]
        closed = {t["id"]: t for t in f["trades"]}
        for e in f["events"]:
            trade = e.get("trade")
            # La entrada y la salida pueden compartir minuto, pero solo la salida conoce el neto.
            result = closed[trade] if e["phase"] == "exit" else {}
            est = e.get("estimate", {})
            context = f["contexts"].get(e.get("asset"))
            if trade and e["phase"] == "signal":
                signals[trade] = context
            if "signal" in e:
                context = signals.get(trade)
            if e["action"] in ("EXIT", "REJECT") and e.get("code") != "invalidated":
                signals.pop(trade, None)
            writer.writerow([sid, model["name"], model["version"], "synthetic", "1m", f["seq"],
                             e["index"], e["time"], e.get("asset"), e.get("trade"), e["action"],
                             e["phase"], e.get("code"), e["reason"], e.get("price"), result.get("costs"),
                             est.get("risk", result.get("risk")), result.get("net"), result.get("duration"),
                             e.get("signal"), _json(e.get("prediction")), _json(est),
                             _json(context), _json(config), _json(result)])
