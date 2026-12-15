"""OI-01. Solo --fetch completa métricas diarias del catálogo USDⓈ-M 2023–24."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from hashlib import md5
from http.client import HTTPSConnection, HTTPException
import json
from pathlib import Path
import shutil
from time import sleep
from xml.etree import ElementTree

import numpy as np
import pandas as pd

from research.carry_data_0130 import ROOT as CATALOG, PRIORITY
from research.leadlag_0210 import CLOCK, FIELDS, validate
from research.micro_data_0140 import ROOT as MICRO, digest, inspect
from research.ofa_data_0150 import ROOT as OFA
from research.pilot_0140 import FUNDING, HEADERS
from research.um import rows

ROOT = OFA.parent/"oi-0220"
CACHE = (CATALOG.parent/"um-0100/metrics", CATALOG.parent/"um-0110/metrics", MICRO, OFA, ROOT)
MANIFEST = "4b5221986b193b5e770d36c6e4635d97988f44ce8eaead8f30edfed8644b7df9"
PANEL = "ea15199078c1c017bbf64fceb5e129d26ebcf2293968f861df677b61fa42befc"
SLOTS = {f"{i//12:02}:{5*(i%12):02}:00": i for i in range(288)}


def catalog():
    source = CATALOG/"sources.json"
    if digest(source) != MANIFEST:
        raise ValueError("manifiesto alterado")
    manifest = json.loads(source.read_bytes())
    result = {}
    for s in PRIORITY:
        for year in (2023, 2024):
            name = f"inventory/{s}-metrics-{year}.xml"
            if digest(CATALOG/name) != manifest[name]["sha256"]:
                raise ValueError(name)
            xml = ElementTree.parse(CATALOG/name)
            entries = {node.findtext("{*}Key"): (int(node.findtext("{*}Size")),
                       node.findtext("{*}ETag").strip('"')) for node in xml.findall("{*}Contents")}
            for key, item in entries.items():
                if not key.endswith(".zip"):
                    continue
                day = key[-14:-4]
                if date.fromisoformat(day).year != year or key != key_for(s, day) or (s, day) in result:
                    raise ValueError(key)
                result[s, day] = (item, entries[key+".CHECKSUM"])
    if len(result) != 3654 or sum(a[0]+b[0] for a, b in result.values()) > 46_000_000:
        raise ValueError("fuera del presupuesto")
    return result


def key_for(s, day):
    return f"data/futures/um/daily/metrics/{s}/{s}-metrics-{day}.zip"


def path_for(s, day):
    name = f"{s}-metrics-{day}.zip"
    return next((p/name for p in CACHE if (p/name).exists() and (p/(name+".CHECKSUM")).exists()),
                ROOT/name)


def budget(items):
    size = 0
    for key, records in items:
        path = path_for(*key)
        for suffix, (length, _) in zip(("", ".CHECKSUM"), records, strict=True):
            if not Path(str(path)+suffix).exists():
                size += length
    if size >= 45_000_000:
        raise ValueError("se requiere otro presupuesto de descarga")
    return size


def check(raw, record):
    if (len(raw), md5(raw, usedforsecurity=False).hexdigest()) != record:
        raise ValueError("tamaño o ETag distinto del inventario")


def batch(items, fetch):
    conn = HTTPSConnection("data.binance.vision", timeout=20)
    try:
        for (s, day), records in items:
            path = path_for(s, day)
            for suffix, record in zip(("", ".CHECKSUM"), records, strict=True):
                target = Path(str(path)+suffix)
                if target.exists() or not fetch or target.parent != ROOT:
                    check(target.read_bytes(), record)
                    continue
                for attempt in range(3):
                    try:
                        conn.request("GET", "/"+key_for(s, day)+suffix)
                        response = conn.getresponse()
                        if response.status != 200:
                            raise OSError(f"{response.status} {target.name}")
                        raw = response.read(record[0]+1)
                        check(raw, record)
                        break
                    except (OSError, HTTPException):
                        conn.close()
                        if attempt == 2:
                            raise
                        sleep(2**attempt)
                with target.open("xb") as f:
                    f.write(raw)
            inspect(path)
    finally:
        conn.close()


def collect(fetch):
    items = list(catalog().items())
    if fetch:
        budget(items)
        ROOT.mkdir(parents=True, exist_ok=True)
        if shutil.disk_usage(ROOT).free < 1_000_000_000:
            raise OSError("sin reserva")
    with ThreadPoolExecutor(8) as pool:
        jobs = [pool.submit(batch, items[i::8], fetch) for i in range(8)]
        for job in jobs:
            job.result()
    print(len(items), "ZIP verificados")


def day_grid(symbol, day, records):
    grid = np.full((288, 2), np.nan)
    seen = set()
    duplicates = off_grid = invalid = 0
    ordered = True
    previous = -1
    for row in records:
        if len(row) != 8 or row[1] != symbol:
            raise ValueError(f"esquema o contrato {symbol} {day}")
        stamp = row[0]
        if stamp[:11] != day+" " or stamp[11:] not in SLOTS:
            off_grid += 1
            continue
        i = SLOTS[stamp[11:]]
        ordered &= i >= previous
        previous = i
        if i in seen:
            duplicates += 1
            grid[i] = np.nan
            continue
        seen.add(i)
        try:
            q, value = map(float, row[2:4])
        except ValueError:
            q = value = np.nan
        if 0 < q < np.inf and 0 < value < np.inf:
            grid[i] = q, value
        else:
            invalid += 1
    return grid, dict(records=len(seen)+duplicates+off_grid, absent=288-len(seen),
                      duplicates=duplicates, invalid=invalid, off_grid=off_grid,
                      out_of_order=not ordered, usable=int(np.isfinite(grid[:, 0]).sum()))


def hourly(x, grid):
    """Los extremos y los 11 cortes interiores deben estar presentes."""
    q = pd.Series(grid[::12, 0], index=x.index)
    # Redondeo a 9 decimales de pb para incluir exactamente el límite de 1 %.
    error = (10000*(grid[::12, 1]/q/x.mark_close.shift()-1).abs()).round(9)
    complete = pd.Series(np.isfinite(grid[:, 0])).rolling(13).sum().iloc[::12].eq(13).to_numpy()
    units = error.le(100)
    volume_error = q.diff().abs() > x.volume.shift()+1e-6
    ok = complete & units & units.shift(fill_value=False) & ~volume_error
    return pd.DataFrame(dict(quantity=q, error_bp=error, incomplete=~complete,
                             volume_error=volume_error,
                             change=(10000*(q/q.shift()-1)).where(ok)))


def market():
    if digest(FUNDING) != PANEL:
        raise ValueError("panel de 0.13.0 alterado")
    cols = ["symbol", "time", "mark_close", "paid_at", "payment_mark", "rate",
            *["perp_"+k for k in FIELDS]]
    x = pd.read_csv(FUNDING, usecols=cols).rename(columns=lambda c: c.removeprefix("perp_"))
    for c in ("time", "paid_at"):
        x[c] = pd.to_datetime(x[c], format="ISO8601", utc=True)
    panel = dict(list(x.set_index("time").groupby("symbol", sort=False)))
    for s in PRIORITY:
        validate(panel[s], CLOCK)
        if not panel[s].mark_close.between(0, np.inf, inclusive="neither").all():
            raise ValueError("marca inválida")
    return panel


def history(symbol, x, entries):
    days, inventory = [], []
    for day in CLOCK[::24].strftime("%Y-%m-%d"):
        key = symbol, day
        meta = dict(symbol=symbol, day=day, listed=key in entries)
        records = ()
        if key in entries:
            path = path_for(*key)
            for suffix, record in zip(("", ".CHECKSUM"), entries[key], strict=True):
                check(Path(str(path)+suffix).read_bytes(), record)
            details = inspect(path)
            if details.pop("header") != HEADERS["metrics"]:
                raise ValueError(f"esquema distinto {path.name}")
            meta.update(details)
            records = rows(path)
            next(records)
        values, stats = day_grid(symbol, day, records)
        inventory.append({**meta, **stats})
        days.append(values)
    return hourly(x, np.vstack(days)), inventory


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    collect(parser.parse_args().fetch)
