"""Paneles anuales separados. El trabajador interior nunca abre el año exterior."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

import numpy as np
import pandas as pd

from ..config import ASSETS
from ..journal import _safe, location
from .indicators import FIELDS, STEPS, aggregate

ROOT = Path.home()/"QuantBacktest"/"ASD-06"
PUBLIC = Path(__file__).resolve().parents[3]/"results/discovery-0.33.0/coverage.json"
MANIFEST = "dc8c94fa80bcfe7efae91e81063aae9060efbcc68c9f92199d72e7dee099ded2"
MINUTE = 60000
DAY = MINUTE*1440


def coverage():
    raw = PUBLIC.read_bytes()
    if not MANIFEST or sha256(raw).hexdigest() != MANIFEST:
        raise ValueError("No se pudo acreditar el inventario ASD-06.")
    return json.loads(raw)


def stamp(year):
    return int(pd.Timestamp(year, 1, 1, tz="UTC").timestamp()*1000)


def filename(asset, year, step):
    if asset not in ASSETS or year not in range(2021, 2025) or step not in (1, 5, 15):
        raise ValueError("Serie fuera de ASD-06.")
    return f"{asset}-{year}-{step}.npz"


def inventory():
    manifest = coverage()
    rows = []
    for row in manifest["grids"]:
        available = True
        for year in range(2021, 2025):
            name = filename(row["asset"], year, min(row["step"], 15))
            path = _safe(location(ROOT/"frames")/name)
            available &= path.is_file() and path.stat().st_size == manifest["files"][name]["bytes"]
        rows.append(row | dict(available=available))
    return rows


def continuous(frames, step):
    common = next(iter(frames.values())).index
    for frame in frames.values():
        common = common.intersection(frame.index)
    if common.empty:
        raise ValueError("No hay calendario común.")
    cuts = np.flatnonzero((common[1:]-common[:-1]) != pd.Timedelta(minutes=step))+1
    for i, j in zip([0, *cuts], [*cuts, len(common)]):
        if j-i > max(32, 10080//step):
            yield {asset: frame.loc[common[i:j]] for asset, frame in frames.items()}


def historical(asset, step, outer=False):
    if type(outer) is not bool or type(step) is not int or step not in STEPS:
        raise ValueError("Reloj o fase inválidos.")
    frames, payments = [], []
    files = coverage()["files"]
    source = min(15, step)
    for year in range(2021, 2025 if outer else 2024):
        name = filename(asset, year, source)
        path = _safe(location(ROOT/"frames")/name)
        if path.stat().st_size != files[name]["bytes"]:
            raise ValueError("Tamaño alterado "+name)
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != files[name]["sha256"]:
            raise ValueError("Cambió la copia de trabajo "+name)
        with np.load(BytesIO(raw), allow_pickle=False) as pack:
            idx, values, fees = pack["clock"], pack["bars"], pack["funding"]
            for clocks in (idx, fees[:, 0]):
                if (not len(clocks) or not np.all(np.diff(clocks) > 0)
                        or clocks[0] < stamp(year) or clocks[-1] >= stamp(year+1)):
                    raise ValueError("Reloj de mercado inválido.")
            frame = pd.DataFrame(values, columns=FIELDS, index=pd.to_datetime(idx, unit="ms", utc=True))
            frames.append(aggregate(frame, source, step))
            payments.append(fees)
    return pd.concat(frames), np.vstack(payments)


def synthetic(asset, step, outer=False):
    n = (180 if outer else 150)*1440//step
    rng = np.random.default_rng(3306+ASSETS.index(asset))
    idx = pd.date_range("2018-11-02", periods=n, freq=f"{step}min", tz="UTC")
    common = np.random.default_rng(330).standard_normal(n)
    price = np.exp(np.cumsum((.002*common+.004*rng.standard_normal(n))*(step/60)**.5))*100
    op = np.r_[100., price[:-1]]
    frame = pd.DataFrame(dict(open=op, close=price), index=idx)
    frame["high"] = np.maximum(op, price)*(1+np.random.default_rng(41).uniform(.0001, .002, n))
    frame["low"] = np.minimum(op, price)*(1-np.random.default_rng(42).uniform(.0001, .002, n))
    for key in ("open", "high", "low", "close"):
        frame["mark_"+key] = frame[key]
    q = np.random.default_rng(433+ASSETS.index(asset)).lognormal(15, .7, n)
    frame["quote"], frame["volume"] = q, q/price
    frame["buy"] = frame.volume*np.random.default_rng(808+ASSETS.index(asset)).uniform(.05, .95, n)
    frame["count"] = np.ceil(q/200)
    first = int(idx[0].timestamp()*1000)
    times = np.arange(first, first+n*step*MINUTE, 480*MINUTE)
    rates = np.where(np.arange(len(times)) % 2, .0001, -.0001)
    return frame, np.column_stack((times, rates, op[(times-first)//(step*MINUTE)]))
