"""ASD-05. Meses de desarrollo verificados, sin red, señales ni etiquetas."""
import csv
from dataclasses import dataclass, replace
from decimal import Decimal, InvalidOperation
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile
import zlib

import numpy as np

from ..alpha import inputs
from ..adaptive.panel import bars
from ..futures import sources
from ..futures.contract import ASSETS, HISTORY
from ..journal import _safe
from ..resources import MIB
from .contract import PROTOCOL, RECIPE_SHA, RESULTS, verified

ELIGIBILITY = RESULTS/"eligibility.json"
ELIGIBILITY_SHA = "e48ccfc43c81f335370924af289737e853197ff4d735b30662422a0c7e6212f4"
ADDENDUM = "06f046759cb1e8cba5f85a1fe2a239fd1c0ad028"
ZIP_LIMIT = 2*MIB
CHECK_LIMIT = 4096
DAY_LIMIT = 256*1024
PRICE = ("open", "high", "low", "close")
VOLUME = ("volume", "quote", "buy")
PAYMENT = ("funding", "funding_mark", "funding_delay_ms")


def data_root():
    return sources._root(Path.home()/"QuantBacktest/ASD-05/data")


@dataclass(frozen=True)
class Subhour(sources.Month):
    minutes: int
    day: int = 0

    def __post_init__(self):
        super().__post_init__()
        if self.funding or type(self.minutes) is not int or self.minutes not in (5, 15):
            raise ValueError("Tipo o frecuencia ajenos a ASD-05.")
        if type(self.day) is not int or not 0 <= self.day <= self.hours//24:
            raise ValueError("Día ajeno al mes.")

    @property
    def filename(self):
        suffix = f"-{self.day:02}" if self.day else ""
        return f"{self.symbol}-{self.minutes}m-{self.period}{suffix}.zip"

    @property
    def url(self):
        base = super().url.replace("/1h/", f"/{self.minutes}m/")
        return base.replace("/monthly/", "/daily/") if self.day else base

    @property
    def api(self):
        if not self.day:
            raise ValueError("Solo se admite REST diaria.")
        start = self.ms+(self.day-1)*86400000
        return (f"https://fapi.binance.com/fapi/v1/{self.kind}?symbol={self.symbol}&interval={self.minutes}m"
                f"&startTime={start}&endTime={start+86399999}&limit={1440//self.minutes}")


def catalog(minutes):
    return (Subhour(m.asset, m.kind, m.period, minutes) for m in sources.catalog() if not m.funding)


def path(root, item, suffix):
    if type(item) is not Subhour or suffix not in ("", ".CHECKSUM") and not (item.day and suffix == ".json"):
        raise ValueError("Objeto ajeno al catálogo.")
    return _safe(sources._root(root)/(item.kind+"-"+item.filename+suffix))


def _csv(item, body, proof):
    check = proof.split()
    if (type(item) is not Subhour or len(body) > (DAY_LIMIT if item.day else ZIP_LIMIT) or len(proof) > CHECK_LIMIT
            or len(check) != 2 or check[0].lower() != sha256(body).hexdigest().encode()
            or check[1].removeprefix(b"*") != item.filename.encode()):
        raise ValueError("CHECKSUM inválido.")
    try:
        with ZipFile(BytesIO(body)) as archive:
            name = item.filename[:-3]+"csv"
            if archive.namelist() != [name] or archive.getinfo(name).file_size > 4*MIB:
                raise ValueError("Se esperaba un único CSV.")
            raw = archive.read(name)
        rows = list(csv.reader(StringIO(raw.decode("utf-8-sig"), newline=""), strict=True))
    except (BadZipFile, csv.Error, RuntimeError, OverflowError, zlib.error) as exc:
        raise ValueError("ZIP o CSV subhorario defectuoso.") from exc
    if rows and rows[0] == sources.HEADER.split(","):
        rows.pop(0)
    return rows


def _ordered(item, rows):
    start, step = item.ms, item.minutes*60000
    first = start+(item.day-1)*86400000 if item.day else start
    end = first+(86400000 if item.day else item.hours*3600000)
    prev = first-1
    for row in rows:
        if type(row) is not list or len(row) != 12:
            raise ValueError("Fila ajena a la fuente.")
        opening = sources._ms(row[0])
        if not prev < opening < end or (opening-first)%step or sources._ms(row[6]) != opening+step-1:
            raise ValueError("Reloj fuera de ventana, repetido o desordenado.")
        prev = opening


def _fill(item, rows, fetch):
    step, n = item.minutes*60000, 1440//item.minutes
    index = {int(row[0]): row for row in rows}
    cols = (1, 2, 3, 4) if item.kind == "markPriceKlines" else (1, 2, 3, 4, 5, 7, 8, 9, 10)
    for day in range(1, 1+item.hours//24):
        d = replace(item, day=day)
        start = d.ms+(day-1)*86400000
        clocks = range(start, start+86400000, step)
        if all(t in index for t in clocks):
            continue
        check = fetch(d, ".CHECKSUM")
        zip_data = fetch(d, "") if check else None
        for source in ("daily", "rest"):
            if source == "daily":
                if not zip_data:
                    continue
                extra = _csv(d, zip_data, check)
            else:
                raw = fetch(d, ".json")
                if not raw:
                    raise ValueError("Falta el día de respaldo.")
                extra = json.loads(raw, parse_float=str)
                if type(extra) is not list or len(extra) != n:
                    raise ValueError("Día REST incompleto.")
            _ordered(d, extra)
            for r in extra:
                ts = int(r[0])
                prior = index.setdefault(ts, r)
                try:
                    if any(Decimal(str(prior[k])) != Decimal(str(r[k])) for k in cols):
                        raise ValueError("Discrepancia entre fuentes.")
                except InvalidOperation as exc:
                    raise ValueError("Precio o volumen de respaldo inválido.") from exc
            if len(extra) == n:
                break
    return [index[t] for t in sorted(index)]


def decode(item, body, proof, fetch=None):
    rows = _csv(item, body, proof)
    _ordered(item, rows)
    count = item.hours*60//item.minutes
    if len(rows) < count and fetch:
        rows = _fill(item, rows, fetch)
    if len(rows) != count:
        raise ValueError("Cantidad de velas incorrecta.")
    trade = item.kind == "klines"
    values = np.asarray([r[1:6]+r[7:11] if trade else r[1:5] for r in rows], dtype=float).T
    o, h, l, c = values[:4]
    if (not np.isfinite(values).all() or (l <= 0).any() or (l > np.minimum(o, c)).any()
            or (h < np.maximum(o, c)).any()):
        raise ValueError("Precios o campos no finitos o incoherentes.")
    if not trade:
        return dict(zip(("mark_"+k for k in PRICE), values, strict=True))
    v, q, count, buy, bought = values[4:]
    if ((values[4:] < 0).any() or any(not str(row[8]).isascii() or not str(row[8]).isdigit() for row in rows)
            or ((v > 0) != (count > 0)).any() or ((v > 0) != (q > 0)).any()
            or (buy > v).any() or (bought > q).any()
            or (q < l*v-.01).any() or (q > h*v+.01).any()):
        raise ValueError("Volumen incompatible con el contrato.")
    return dict(zip(PRICE, values[:4], strict=True), volume=v, quote=q, buy=buy)


def record(item, suffix, raw):
    return dict(day=item.day, suffix=suffix, url=item.api if suffix == ".json" else item.url+suffix,
                bytes=len(raw), sha256=sha256(raw).hexdigest())


def coverage(records, minutes):
    result = []
    for row in inputs.approved()["coverage"]:
        symbol = row["symbol"]
        counts = {k: sum(r["rows"] for r in records if r["symbol"] == symbol and r["kind"] == k)
                  for k in ("klines", "markPriceKlines")}
        if any(n != (17520*60//minutes[0] if minutes[0] < 60 else 0) for n in counts.values()):
            raise ValueError("Cobertura subhoraria incompleta.")
        result.append(dict(symbol=symbol, funding=row["payments"], delayed=row["delayed"], proxy=row["proxy"],
                           inactive=sum(r["inactive"] for r in records if r["symbol"] == symbol),
                           pairs={str(f): 17520*60//f for f in minutes}))
    return result


def approved():
    proof = verified(ELIGIBILITY, ELIGIBILITY_SHA)
    minutes, records = proof["minutes"], proof["records"]
    if (proof["id"] != "ASD-05" or proof["protocol"] != PROTOCOL or proof["recipe"] != RECIPE_SHA
            or proof["addendum"] != ADDENDUM
            or proof["labels"] or proof["returns"] or proof["source_sha256"] != HISTORY["sha256"]
            or minutes not in ([5, 15, 60, 240], [15, 60, 240], [60, 240])
            or len(records) != (240 if minutes[0] < 60 else 0)
            or coverage(records, minutes) != proof["coverage"]):
        raise ValueError("No se acreditó la cobertura publicada de ASD-05.")
    return proof


def _archives(proof):
    step = proof["minutes"][0]
    if step >= 60:
        return
    root = data_root()
    for item, entry in zip(catalog(step), proof["records"], strict=True):
        files = {}
        for ref in entry["originals"]:
            d = replace(item, day=ref["day"])
            suffix = ref["suffix"]
            limit = CHECK_LIMIT if suffix == ".CHECKSUM" else DAY_LIMIT if d.day else ZIP_LIMIT
            raw = sources._bytes(path(root, d, suffix), limit)
            if record(d, suffix, raw) != ref:
                raise ValueError(f"Cambió el original de {d.kind} {d.filename}.")
            files[d, suffix] = raw
        yield item, files


def preflight():
    try:
        proof = approved()
        prior = inputs.preflight()
        months = prior["months"] + sum(1 for _ in _archives(proof))
    except OSError as exc:
        raise ValueError("Faltan originales de ASD-05 o su manifiesto. Revisá la caché local.") from exc
    return dict(months=months, source=prior["source"], symbols=prior["symbols"], manifest=ELIGIBILITY_SHA,
                minutes=proof["minutes"], coverage=proof["coverage"], excluded=proof["excluded"],
                enabled=[f"{f}m" if f < 60 else f"{f//60}h" for f in proof["minutes"]])


def aggregate(frame, factor):
    if factor not in (3, 4, 12) or len({a.shape for a in frame.values()}) != 1:
        raise ValueError("Bloque o columnas sin alineación.")
    out = {}
    for name, column in frame.items():
        groups = column.reshape(-1, factor, column.shape[1])
        if name in VOLUME:
            result = groups.sum(axis=1)
        elif name in PAYMENT:
            if groups[:, 1:].any():
                raise ValueError("Pago fuera de la apertura del grupo.")
            result = groups[:, 0]
        elif name.endswith("open"):
            result = groups[:, 0]
        elif name.endswith("close"):
            result = groups[:, -1]
        elif name.endswith("high"):
            result = groups.max(axis=1)
        elif name.endswith("low"):
            result = groups.min(axis=1)
        else:
            raise ValueError("Columna sin agregación definida.")
        out[name] = result
    return out


def _empty(step):
    fields = (*PRICE, *("mark_"+k for k in PRICE), *VOLUME, *PAYMENT)
    return {k: np.zeros((17520*60//step, len(ASSETS))) for k in fields}


def _hourly():
    frame = _empty(60)
    for j, (market, marks, payments) in enumerate(inputs.verified_series()):
        for k, values in bars(market, marks, 1).items():
            frame["mark_close" if k == "mark" else k][:, j] = values
        for k in ("open", "high", "low"):
            frame["mark_"+k][:, j] = [float(getattr(b, k)) for b in marks]
        for i, payment in payments.items():
            frame["funding"][i, j] = payment.rate
            frame["funding_mark"][i, j] = payment.mark or 0
            frame["funding_delay_ms"][i, j] = (payment.at-market.candles[i].timestamp)//sources.MS
    return frame


def load():
    proof = approved()
    hourly = _hourly()
    frames = {60: hourly, 240: aggregate(hourly, 4)}
    step = proof["minutes"][0]
    if step < 60:
        fine = _empty(step)
        start = next(catalog(step)).ms
        for item, files in _archives(proof):
            i, j = (item.ms-start)//(step*60000), ASSETS.index(item.asset)
            cols = decode(item, files[item, ""], files[item, ".CHECKSUM"], lambda d, s: files.get((d, s)))
            for k, values in cols.items():
                fine[k][i:i+len(values), j] = values
        for k in PAYMENT:
            fine[k][::60//step] = hourly[k]
        frames[step] = fine
        if step == 5:
            frames[15] = aggregate(fine, 3)
    return {f: frames[f] for f in proof["minutes"]}
