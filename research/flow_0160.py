"""FPR-01. Calendario, fuentes y señales, sin lectura de retornos posteriores."""
from pathlib import Path

import numpy as np
import pandas as pd

from quant_backtest.microstructure import OHLCV
from research import ofa_data_0150 as src
from research.micro_data_0140 import digest
from research.preflight_0150 import minutes, funding_and_hourly

PROTOCOL = "66d4e0a9896c4b2cd0fc9f370e74780f15b35f183546c6fe0e419c5e16a70c26"
PRE = Path("results/ofa-preflight-0.15.0")
START = pd.Timestamp("2023-11-01", tz="UTC")
END = pd.Timestamp("2024-02-01", tz="UTC")
STEP = pd.Timedelta(minutes=5)
HORIZON = 6 * STEP
GAP = ("BTCUSDT", "2023-11-10")


def verify_sources():
    src.registration()
    checks = {
        Path("docs/protocolo-0.16.0.md"): PROTOCOL,
        PRE/"inventory.csv": "5617edcbc99fb28913362f971b8367c88eb92b6334887f9aac3496e2d4de390e",
        PRE/"detail_inventory.csv": "1326ee3bb8e5c8193b0819be0d3fec5be43f3c5b3363eab56094f154610ba33e",
    }
    for path, expected in checks.items():
        if digest(path) != expected:
            raise ValueError(f"registro modificado {path}")
    oi = set()
    for name in ("inventory", "detail_inventory"):
        for r in pd.read_csv(PRE/f"{name}.csv").itertuples():
            if r.kind == "trades":
                continue
            if r.kind == "rest":
                path = next(p for p, url in src.rest(r.symbol, r.date) if url == r.url)
            else:
                path = src.archive(r.symbol, r.date, r.kind)
            if digest(path) != r.sha256:
                raise ValueError(f"original alterado {path}")
            if r.kind == "metrics":
                oi.add((r.symbol, r.date))
    return oi


def interest(symbol, day, clock):
    x = pd.read_csv(src.archive(symbol, day, "metrics")).sort_values("create_time")
    times = pd.DatetimeIndex(pd.to_datetime(x.create_time, utc=True))
    if not (x.symbol == symbol).all() or not (times + STEP).equals(clock):
        raise ValueError("OI desalineado")
    # Disponibilidad a los cinco minutos. Los ceros invalidan también el cambio siguiente.
    return x.sum_open_interest.where(x.sum_open_interest > 0).pct_change(fill_method=None).to_numpy()


def aggregate(bars, hourly):
    if (len(bars) != 1440 or not np.isfinite(bars).all().all()
            or (bars[["low", "quote", "volume", "trades"]] <= 0).any().any()
            or not bars.buy.between(0, bars.volume).all()
            or not bars.open.between(bars.low, bars.high).all()
            or not bars.close.between(bars.low, bars.high).all()):
        raise ValueError("minutos inválidos")
    if not np.allclose(bars.volume.to_numpy().reshape(24, 60).sum(axis=1),
                       hourly.perp_volume, rtol=0, atol=1e-6):
        raise ValueError("volumen horario")
    x = bars.groupby(bars.index // 5).agg(OHLCV)
    x[["buy", "volume"]] = x[["buy", "volume"]].round(4)
    return x


def features(bars):
    """Un solo tramo completo. El índice representa el instante de señal."""
    if (bars.empty or bars.index.tz is None or str(bars.index.tz) != "UTC"
            or bars.index[0] <= START or bars.index[-1] > END
            or bars.index[0].floor("5min") != bars.index[0]
            or not (bars.index.to_series().diff().iloc[1:] == STEP).all()):
        raise ValueError("reloj de señal")
    x = bars.copy()
    v = x.volume.where(x.volume > 0)
    x["buy_share"] = x.buy / v
    x["sell_share"] = (v - x.buy) / v
    signed = 2*x.buy - v
    x["delta"] = signed / v
    x["move"] = 10000*(x.close/x.open - 1)
    x["sigma"] = np.sqrt(x.move.shift().pow(2).rolling(20).mean())
    x["response"] = x.move.abs()/x.sigma.where(x.sigma > 0)
    x["score"] = -x.delta/(1 + x.response)
    x["rvol"] = v/v.shift().rolling(20).mean()
    session = (x.index - STEP).normalize()
    x["cvd"] = signed.groupby(session).cumsum()
    vwap = x.quote.groupby(session).cumsum()/v.groupby(session).cumsum()
    x["vwap_gap"] = 10000*(x.close/vwap - 1)
    x["structure"] = np.select(
        [x.close > x.high.shift().rolling(20).max(), x.close < x.low.shift().rolling(20).min()],
        ["superior", "inferior"], default="dentro")
    return x


def panel():
    oi = verify_sources()
    hourly = funding_and_hourly()
    frames, coverage = [], []
    for symbol in src.PRIORITY:
        sessions = []
        for month in src.MONTHS:
            for day, bars in minutes(symbol, month):
                key = symbol, day
                valid = key != GAP
                coverage.append(dict(symbol=symbol, day=day, minutes=len(bars), valid=valid,
                                     rest=day == src.REPAIRS[symbol], oi=key in oi))
                if not valid:
                    continue
                x = aggregate(bars, hourly.get_group(key))
                x.index = pd.date_range(day, periods=289, freq=STEP, tz="UTC")[1:]
                x["oi_change"] = interest(symbol, day, x.index) if key in oi else np.nan
                sessions.append(x)
        bars = pd.concat(sessions)
        runs = bars.index.to_series().diff().ne(STEP).cumsum()
        for run, segment in bars.groupby(runs):
            f = features(segment).assign(symbol=symbol, run=run)
            frames.append(f.rename_axis("time").reset_index())
    coverage = pd.DataFrame(coverage)
    if list(zip(coverage.symbol, coverage.day)) != [(s, d) for s in src.PRIORITY for d in src.DAYS]:
        raise ValueError("calendario incompleto")
    return pd.concat(frames, ignore_index=True), coverage
