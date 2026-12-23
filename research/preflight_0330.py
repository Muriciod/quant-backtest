"""Reconstrucción técnica de paneles cerrados por año. No calcula indicadores ni retornos."""
from calendar import monthrange
from contextlib import closing
from hashlib import sha256
from io import BytesIO
import json
import shutil
from zipfile import ZipFile

import numpy as np
import pandas as pd

from quant_terminal.discovery.config import ASSETS, canonical, digest
from quant_terminal.discovery.futures.sources import HEADER, RATES
from quant_terminal.discovery.journal import acquire, location, _safe
from quant_terminal.discovery.lab.data import DAY, FIELDS, MINUTE, PUBLIC, ROOT, STEPS, aggregate, filename, stamp
from .sources_0330 import Cache, GRIDS, HOME, RAW, RESERVE, address, checked

MS = {"1m": MINUTE, "5m": 5*MINUTE, "15m": 15*MINUTE, "1h": 60*MINUTE, "fundingRate": 480*MINUTE}
OHLC = ["open", "high", "low", "close"]


def decode(data, kind, first, stop, period):
    funding = kind == "fundingRate"
    header = (RATES if funding else HEADER).encode()
    content = data.removeprefix(b"\xef\xbb\xbf")
    if content.split(b"\n", 1)[0].rstrip(b"\r") == header:
        content = content.split(b"\n", 1)[1]
    n = 3 if funding else 12
    if not content or content.count(b",") != (n-1)*len(content.splitlines()):
        raise ValueError("Columnas inválidas.")
    raw = pd.read_csv(BytesIO(content), header=None, dtype=float, skip_blank_lines=False).to_numpy()
    if raw.shape[1] != n or not np.isfinite(raw).all():
        raise ValueError("Valor no finito.")
    t = raw[:, 0]
    if (np.any(t % 1) or np.any(t < first) or np.any(t >= stop) or np.any(np.diff(t) <= 0)):
        raise ValueError("Reloj mixto, desordenado o repetido.")
    if funding:
        if (np.any(t % period >= 60000) or np.any(raw[:, 1] != 8) or np.any(abs(raw[:, 2]) >= 1)
                or not np.array_equal(t//period, np.arange(first, stop, period)//period)):
            raise ValueError("Pagos ausentes o fuera de calendario.")
        return raw[:, (0, 2)]
    if np.any(t % period) or np.any(raw[:, 6] != t+period-1):
        raise ValueError("Alineación temporal inválida.")
    o, h, low, c = raw[:, 1:5].T
    if np.any((low <= 0) | (low > np.minimum(o, c)) | (h < np.maximum(o, c))):
        raise ValueError("OHLC incoherente.")
    frame = pd.DataFrame(raw[:, 1:5], index=t.astype(np.int64), columns=OHLC)
    if kind == "klines":
        v, q, count, buy, bq = raw[:, [5, 7, 8, 9, 10]].T
        if (np.any(raw[:, [5, 7, 8, 9, 10]] < 0) or np.any((count % 1 != 0) | ((v > 0) != (count > 0)) |
                ((q > 0) != (v > 0)) | (buy > v) | (bq > q) | (q < v*low-.01) | (q > v*h+.01))):
            raise ValueError("Volumen o número de operaciones incompatible.")
        frame["volume"], frame["quote"], frame["buy"], frame["count"] = v, q, buy, count
    return frame


def read(cache, name, url, kind, step, start, end, entries, daily=False):
    parts = []
    for suffix, limit in ((".CHECKSUM", 4096), ("", GRIDS[step]*1048576)):
        path = _safe(cache.root/(name+suffix))
        legacy = _safe(HOME/"ASD-05/data"/(name+suffix))
        if daily and not path.exists():
            if legacy.is_file():
                raw = legacy.read_bytes()
            else:
                try:
                    raw = cache.fetch(url+suffix, limit)
                except ValueError:
                    return None
            cache.log("cache", name=path.name, sha256=sha256(raw).hexdigest(), url=url+suffix,
                      cached=len(raw), copied=len(raw) if legacy.is_file() else 0)
            cache.originals[path.name] = sha256(raw).hexdigest()
            with path.open("xb") as f:
                f.write(raw)
        if path.stat().st_size > limit:
            raise ValueError("Tamaño incompatible.")
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != cache.originals[path.name]:
            raise ValueError("Huella alterada en "+name)
        parts.append(raw)
    proof, body = parts
    checked(body, proof, name.split("-", 1)[1])
    entries.append(dict(url=url, sha256=sha256(body).hexdigest(), check=sha256(proof).hexdigest(), bytes=len(body)))
    with ZipFile(BytesIO(body)) as z:
        member = name.split("-", 1)[1][:-3]+"csv"
        if z.namelist() != [member] or z.getinfo(member).file_size > 16*1048576:
            raise ValueError("Miembros ZIP inválidos.")
        return decode(z.read(member), kind, start, end, MS[step])


def series(cache, asset, year, step, kind, entries, gaps):
    months = []
    for month in range(1, 13):
        key = (kind, asset+"USDT", step, f"{year}-{month:02}")
        name, url = address(key)
        start = int(pd.Timestamp(year, month, 1, tz="UTC").timestamp()*1000)
        end = start+monthrange(year, month)[1]*DAY
        try:
            frame = read(cache, name, url, kind, step, start, end, entries)
        except ValueError as exc:
            raise ValueError(name+" · "+str(exc)) from exc
        if kind == "fundingRate":
            months.append(frame)
            continue
        missing = pd.Index(np.arange(start, end, MS[step])).difference(frame.index)
        if len(missing):
            for day in sorted(set((missing-start)//DAY)):
                suffix = f"-{day+1:02}.zip"
                day_name = name[:-4]+suffix
                day_url = url.replace("/monthly/", "/daily/")[:-4]+suffix
                a = start+int(day)*DAY
                other = read(cache, day_name, day_url, kind, step, a, a+DAY, entries, True)
                filled = 0
                if other is not None:
                    same = frame.index.intersection(other.index)
                    if not frame.loc[same].equals(other.loc[same]):
                        raise ValueError("Fuentes incompatibles "+day_name)
                    extra = other.loc[other.index.difference(frame.index)]
                    filled = len(extra)
                    frame = pd.concat((frame, extra)).sort_index()
                lost = missing[(missing >= a) & (missing < a+DAY)].difference(frame.index)
                gaps.append(dict(file=name, day=int(day)+1, recovered=filled, missing=lost.tolist()))
        months.append(frame)
    return np.vstack(months) if kind == "fundingRate" else pd.concat(months)


def preflight():
    folder = location(ROOT/"frames")
    folder.mkdir(exist_ok=True)
    entries, gaps, files, grids, index = [], [], {}, [], []
    with closing(acquire(RAW)):
        cache = Cache(RAW)
        for asset in ASSETS:
            counts = dict.fromkeys(STEPS, 0)
            for year in range(2021, 2025):
                print(asset, year, flush=True)
                def get(step, kind):
                    return series(cache, asset, year, step, kind, entries, gaps)
                fees = get("fundingRate", "fundingRate")
                idx = get("1h", "indexPriceKlines")
                index.append(dict(asset=asset, year=year, index_hours=len(idx), payments=len(fees)))
                for step in (15, 5, 1):
                    if shutil.disk_usage(folder).free < RESERVE+256*1048576:
                        raise ValueError("Reserva de disco.")
                    trade = get(f"{step}m", "klines")
                    marks = get(f"{step}m", "markPriceKlines")
                    pay = fees[:, 0].astype(np.int64)//(480*MINUTE)*(480*MINUTE)
                    marks_at = marks.open.reindex(pay)
                    # Una marca de pago ausente corta el segmento y excluye solo ese intervalo.
                    frame = trade.join(marks.add_prefix("mark_"), how="inner")[list(FIELDS)]
                    frame = frame.drop(index=pay[marks_at.isna()], errors="ignore")
                    payments = np.column_stack((fees, marks_at.to_numpy()))[marks_at.notna()]
                    name = filename(asset, year, step)
                    path = _safe(folder/name)
                    data = BytesIO()
                    np.savez_compressed(data, clock=frame.index.to_numpy(), bars=frame.to_numpy(), funding=payments)
                    body = data.getvalue()
                    sha = sha256(body).hexdigest()
                    if path.exists():
                        if sha256(path.read_bytes()).hexdigest() != sha:
                            raise ValueError("No sobrescribir derivados anteriores.")
                    else:
                        with path.open("xb") as out:
                            out.write(body)
                    files[name] = dict(sha256=sha, bytes=len(body), rows=len(frame), inactive=int((frame.volume == 0).sum()))
                    counts[step] += len(frame)
                    if step == 15:
                        frame.index = pd.to_datetime(frame.index, unit="ms", utc=True)
                        for interval in (60, 240, 1440):
                            counts[interval] += len(aggregate(frame, 15, interval))
            for step, n in counts.items():
                expected = (stamp(2025)-stamp(2021))//(step*MINUTE)
                grids.append(dict(asset=asset, step=step, rows=n, missing=expected-n))
        manifest = dict(study="ASD-06", protocol="eedd650", files=files, grids=grids, gaps=gaps, index=index,
                        originals=digest(entries), count=len(entries), downloaded=cache.downloaded, returns=False)
        private = _safe(ROOT/"sources.json")
        if private.exists() and json.loads(private.read_bytes()) != entries:
            raise ValueError("Ya se registró otro inventario.")
        if not private.exists():
            with private.open("x", encoding="utf8") as out:
                out.write(canonical(entries))
        PUBLIC.parent.mkdir(exist_ok=True, parents=True)
        with PUBLIC.open("x", encoding="utf8", newline="\n") as out:
            out.write(json.dumps(manifest, indent=2, ensure_ascii=False)+"\n")
        print(sha256(PUBLIC.read_bytes()).hexdigest(), grids)


if __name__ == "__main__":
    preflight()
