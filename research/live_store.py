"""Archivos inmutables por hora de recepción UTC y contrato."""
from collections import Counter
from datetime import datetime, timezone
import errno
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
from uuid import uuid4

from research.pilot_0170 import external
from research.live_book import Sync


def location(path):
    path = external(path)
    clouds = [Path(v).resolve() for k,v in os.environ.items() if k.lower().startswith("onedrive") and v]
    if any(path.is_relative_to(c) for c in clouds) or any(
            (p/".git").exists() for p in [path, *path.parents]):
        raise ValueError("Directorio sincronizado o dentro de Git")
    return path


def encode(value):
    return json.dumps(value, separators=(",", ":"), allow_nan=False).encode() + b"\n"


def usage(root):
    return sum(f.stat().st_size for f in root.rglob("*") if f.is_file())


class Archive:
    def __init__(self, root, limit):
        self.root = location(root)
        self.limit = limit
        self.used = usage(root)
        self.parts = {}
        self.session = uuid4().hex

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        failure = None
        for symbol in list(self.parts):
            try:
                self.close(symbol)
            except OSError as e:
                failure = e
        if failure:
            raise failure

    def add(self, symbol, received, kind, data):
        stamp = datetime.fromtimestamp(received//1000000, timezone.utc)
        if stamp.year <= 2025:
            raise ValueError("Fecha fuera del período de captura")
        hour = stamp.strftime("%Y-%m-%d/%H")
        if symbol in self.parts and self.parts[symbol]["hour"] != hour:
            self.close(symbol)
        if symbol not in self.parts:
            folder = self.root/hour[:10]/symbol
            location(folder).mkdir(parents=True, exist_ok=True)
            path = folder/f"{hour[-2:]}-{self.session}.jsonl.gz.part"
            self.parts[symbol] = dict(hour=hour, path=path, first=received,
                                      buf=bytearray(), counts=Counter(), sha=hashlib.sha256())
        p = self.parts[symbol]
        p["buf"].extend(encode(dict(received_us=received, kind=kind, data=data)))
        p["last"] = received
        p["counts"][kind] += 1
        if len(p["buf"]) >= 262144:
            self.flush(symbol)

    def flush(self, symbol):
        p = self.parts[symbol]
        if not p["buf"]:
            return
        chunk = gzip.compress(p["buf"], compresslevel=3, mtime=0)
        # Reservar los metadatos pendientes y margen físico para el cierre.
        if (self.used + len(chunk) + 4096*len(self.parts) > self.limit
                or shutil.disk_usage(self.root).free < 256*1024**2 + len(chunk)):
            raise OSError(errno.ENOSPC, "Límite de almacenamiento o reserva de disco")
        with p["path"].open("ab") as f:
            f.write(chunk)
        self.used += len(chunk)
        p["sha"].update(chunk)
        p["buf"].clear()
        p["saved"] = dict(first_us=p["first"], last_us=p["last"], counts=p["counts"].copy(),
                          sha256=p["sha"].hexdigest())

    def close(self, symbol):
        p = self.parts[symbol]
        try:
            self.flush(symbol)
        finally:
            self.parts.pop(symbol)
            if "saved" in p:
                path = p["path"].with_suffix("")
                meta = encode(p["saved"])
                with path.with_suffix(".meta").open("xb") as f:
                    f.write(meta)
                self.used += len(meta)
                p["path"].rename(path)


def verify(root):
    if any(root.rglob("*.part")):
        raise ValueError("Hay segmentos abiertos o incompletos")
    files = sorted(root.rglob("*.jsonl.gz"))
    if not files or len(files) != len(list(root.rglob("*.jsonl.meta"))):
        raise ValueError("Faltan archivos o metadatos")
    totals = Counter()
    books = {}
    errors = 0
    coverage = {}
    for path in files:
        symbol = path.parent.name
        key = (symbol,path.name[3:].split(".")[0])
        book = books.setdefault(key,Sync())
        meta = json.loads(path.with_suffix(".meta").read_bytes())
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != meta["sha256"]:
                raise ValueError(f"SHA-256 distinto en {path}")
        counts = Counter()
        last = meta["first_us"]
        with gzip.open(path) as f:
            for line in f:
                r = json.loads(line)
                t = r["received_us"]
                if t < last or (not counts and t != last):
                    raise ValueError(f"Reloj incorrecto en {path}")
                last = t
                kind, msg = r["kind"], r["data"]
                counts[kind] += 1
                if kind == "refresh" or (kind == "interruption" and msg["route"] == "public"):
                    book = books[key] = Sync()
                elif kind == "end":
                    books.pop(key,None)
                    coverage.setdefault(symbol,Counter()).update(msg["counts"])
                elif kind in ("snapshot","depthUpdate","synced"):
                    try:
                        if kind == "snapshot":
                            book.snapshot(t,msg)
                        elif kind == "depthUpdate":
                            book.update(t,msg)
                        elif book.last != msg["u"]:
                            raise ValueError("Sincronización no reproducible")
                    except (ValueError,KeyError,ArithmeticError,TypeError):
                        errors += 1
                        book = books[key] = Sync()
        if counts != meta["counts"] or last != meta["last_us"]:
            raise ValueError(f"Cobertura incorrecta en {path}")
        totals.update(counts)
    return dict(files=len(files), events=totals.total(), counts=totals,
                sequence_errors=errors,unfinished=len(books),closed_sessions=coverage)
