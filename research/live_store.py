"""Archivos inmutables por hora de recepción UTC y contrato."""
from collections import Counter
from datetime import datetime, timezone
import errno
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
from uuid import uuid4

import zstandard as zstd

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


# Los precios de los dos contratos suelen venir con dos decimales.
# Ante otra representación se guarda el lado íntegro, sin redondear.
_PRICE = re.compile(r"(?:0|[1-9][0-9]{0,15})\.[0-9]{2}")


def pack_side(rows):
    deltas, sizes = [], []
    last = 0
    for price, size in rows:
        if not isinstance(price, str) or not _PRICE.fullmatch(price):
            return rows
        current = int(price.replace(".", ""))
        deltas.append(current-last)
        sizes.append(size)
        last = current
    return {"dp":deltas, "q":sizes}


def unpack_side(side):
    if isinstance(side, list):
        return side
    price = 0
    rows = []
    for delta, size in zip(side["dp"], side["q"], strict=True):
        price += delta
        rows.append([f"{price//100}.{price%100:02}", size])
    return rows


SIDES = {"snapshot": ("bids","asks"), "depthUpdate": ("b","a")}
PROFILES = ("FULL","RESEARCH")
MAX_JUMP_US = 50_000


def compact(t, mono, kind, data):
    if kind in SIDES:
        data = data.copy()
        for key in SIDES[kind]:
            data[key] = pack_side(data[key])
    return encode([t, None if mono is None else mono-t, kind, data])


def records(path):
    if path.suffix == ".gz":
        with gzip.open(path) as f:
            for line in f:
                yield json.loads(line)
        return
    with zstd.open(path, "rt", encoding="utf8") as f:
        for line in f:
            t, delta, kind, data = json.loads(line)
            if kind in SIDES:
                for key in SIDES[kind]:
                    data[key] = unpack_side(data[key])
            row = dict(received_us=t, kind=kind, data=data)
            if delta is not None:
                row["monotonic_us"] = t+delta
            yield row


class Archive:
    def __init__(self, root, limit, profile=None, reserve=256*1024**2):
        if profile not in (*PROFILES, None) or reserve < 0:
            raise ValueError("Perfil o reserva inválida")
        self.profile = profile
        self.reserve = reserve
        self.codec = zstd.ZstdCompressor(level=5, write_checksum=True) if profile else None
        self.previous = {}
        self.ticker_second = {}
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

    def add(self, symbol, received, kind, data, mono=None):
        stamp = datetime.fromtimestamp(received//1000000, timezone.utc)
        if stamp.year <= 2025:
            raise ValueError("Fecha fuera del período de captura")
        if self.profile == "RESEARCH" and kind == "bookTicker":
            second = received//1_000_000
            if self.ticker_second.get(symbol) == second:
                return
            self.ticker_second[symbol] = second
        hour = stamp.strftime("%Y-%m-%d/%H")
        if symbol in self.parts and self.parts[symbol]["hour"] != hour:
            self.close(symbol)
        if symbol not in self.parts:
            folder = self.root/hour[:10]/symbol
            location(folder).mkdir(parents=True, exist_ok=True)
            suffix = "zst" if self.codec else "gz"
            path = folder/f"{hour[-2:]}-{self.session}.jsonl.{suffix}.part"
            self.parts[symbol] = dict(hour=hour, path=path, first=received,
                                      buf=bytearray(), counts=Counter(), sha=hashlib.sha256())
        p = self.parts[symbol]
        if self.codec:
            p["buf"].extend(compact(received, mono, kind, data))
        else:
            p["buf"].extend(encode(dict(received_us=received, kind=kind, data=data)))
        p["last"] = received
        p["counts"][kind] += 1
        if len(p["buf"]) >= 262144:
            self.flush(symbol)

    def flush(self, symbol):
        p = self.parts[symbol]
        if not p["buf"]:
            return
        chunk = (self.codec.compress(p["buf"]) if self.codec else
                 gzip.compress(p["buf"], compresslevel=3, mtime=0))
        # Reservar los metadatos pendientes y margen físico para el cierre.
        if (self.used + len(chunk) + 4096*len(self.parts) > self.limit
                or shutil.disk_usage(self.root).free < self.reserve + len(chunk) + 4096*len(self.parts)):
            raise OSError(errno.ENOSPC, "Límite de almacenamiento o reserva de disco")
        try:
            with p["path"].open("ab") as f:
                if f.write(chunk) != len(chunk):
                    raise OSError(errno.EIO,"Bloque incompleto")
        except OSError:
            # La cola puede ser parcial. Conservar .part sin reintentar ni sellar.
            p.pop("saved",None)
            p["buf"].clear()
            raise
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
                if self.codec:
                    p["saved"].update(profile=self.profile, previous_sha256=self.previous.get(symbol),
                                      format="l2-v1")
                    self.previous[symbol] = p["saved"]["sha256"]
                meta = encode(p["saved"])
                with path.with_suffix(".meta").open("xb") as f:
                    f.write(meta)
                self.used += len(meta)
                p["path"].rename(path)


def segments(root, session=None):
    prefix = f"*-{session}" if session else "*"
    if session and not re.fullmatch("[a-f0-9]{32}", session):
        raise ValueError("Sesión inválida")
    if any(root.rglob(prefix+".jsonl.*.part")):
        raise ValueError("Hay segmentos abiertos o incompletos")
    files = sorted(f for ext in ("gz","zst") for f in root.rglob(prefix+".jsonl."+ext))
    if not files or len(files) != len(list(root.rglob(prefix+".jsonl.meta"))):
        raise ValueError("Faltan archivos o metadatos")
    return files


def verified(files):
    previous = {}
    required = set()
    for path in files:
        symbol = path.parent.name
        key = (symbol,path.name[3:].split(".")[0])
        meta = json.loads(path.with_suffix(".meta").read_bytes())
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != meta["sha256"]:
                raise ValueError(f"SHA-256 distinto en {path}")
        last, mono, digest = previous.get(key, (0,0,None))
        if path.suffix == ".zst" and (meta["format"] != "l2-v1"
                or meta["profile"] not in PROFILES or meta["previous_sha256"] != digest):
            raise ValueError(f"Segmento ausente o formato inválido en {path}")
        counts = Counter()
        for r in records(path):
            t = r["received_us"]
            if t < last or (not counts and t != meta["first_us"]) or r.get("monotonic_us",mono) < mono:
                raise ValueError(f"Reloj incorrecto en {path}")
            last, mono = t, r.get("monotonic_us",mono)
            counts[r["kind"]] += 1
            if r["kind"] == "start":
                required.update((s,key[1]) for s in r["data"].get("symbols",[]))
            yield key, r
        if counts != meta["counts"] or not counts or last != meta["last_us"]:
            raise ValueError(f"Cobertura incorrecta en {path}")
        previous[key] = last, mono, meta["sha256"]
    if required.difference(previous):
        raise ValueError("Falta un contrato de la sesión")


def verify(root, session=None):
    files = segments(root,session)
    totals = Counter()
    books = {}
    errors = 0
    coverage = {}
    timing = Counter()
    for key, r in verified(files):
        if key not in books:
            books[key] = Sync()
        book = books[key]
        t, kind, msg = r["received_us"], r["kind"], r["data"]
        totals[kind] += 1
        if kind == "clock":
            timing["untrusted"] += not msg.get("ok",False)
            timing["max_abs_offset_ms"] = max(timing["max_abs_offset_ms"],abs(msg["offset_ms"]))
            timing["max_rtt_ms"] = max(timing["max_rtt_ms"],msg["rtt_ms"])
        if kind == "clock_fault" or (kind == "interruption" and abs(msg.get("jump_us",0)) > MAX_JUMP_US):
            timing["jumps"] += 1
        if kind == "refresh" or (kind == "interruption" and msg["route"] == "public"):
            books[key] = Sync()
        elif kind == "end":
            books.pop(key)
            coverage.setdefault(key[0],Counter()).update(msg["counts"])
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
                books[key] = Sync()
    return dict(files=len(files), events=totals.total(), counts=totals, timing=timing,
                sequence_errors=errors,unfinished=len(books),closed_sessions=coverage)
