"""Contraste con agregación por reloj y búsqueda inversa de las ventanas de funding."""
import argparse
from decimal import Decimal
import json
from pathlib import Path

import numpy as np
import pandas as pd

from research.figures_0160 import render
from research.micro_data_0140 import digest
from research.preflight_0150 import minutes, src
from research.study_0150 import market


def verify(folder):
    reference = Path("results/flow-0.16.0/decision.json")
    meta = json.loads(reference.read_bytes())
    if digest(folder/"decision.json") != digest(reference):
        raise ValueError("registro distinto")
    for name, expected in meta["hashes"].items():
        if digest(folder/name) != expected:
            raise ValueError(name)
    if render(folder).encode() != Path("docs/flow-0.16.0.svg").read_bytes():
        raise ValueError("gráficos distintos")

    rows = pd.read_csv(folder/"observations.csv", parse_dates=["time"])
    flows, _ = market()
    for s in src.PRIORITY:
        sessions = []
        for month in src.MONTHS:
            for day, raw in minutes(s, month):
                if (s, day) == ("BTCUSDT", "2023-11-10"):
                    continue
                raw.index = pd.date_range(day, periods=1440, tz="UTC", freq="min")
                sessions.append(raw)
        bars = pd.concat(sessions).resample("5min", label="right").agg(
            dict(open="first", close="last", volume="sum", buy="sum"))
        move = (bars.close-bars.open)/bars.open
        scale = np.sqrt((move**2).rolling(20).sum().shift()/20)
        score = (1-2*bars.buy/bars.volume)/(1+move.abs()/scale)
        y = 10000*bars.close.pct_change(6, fill_method=None).shift(-6)
        check = pd.DataFrame(dict(score=score, y=y)).iloc[:-7].dropna()
        recorded = rows[rows.symbol == s].set_index("time")
        if not check.index.equals(recorded.index):
            raise ValueError(f"reloj distinto {s}")
        np.testing.assert_allclose(check.score, recorded.score, rtol=0, atol=1e-10)
        np.testing.assert_allclose(check.y, recorded.y, rtol=0, atol=1e-7)

        cash = pd.Series(0., index=recorded.index)
        for r in flows[(flows.symbol == s) & flows.time.str[:7].isin(src.MONTHS)].itertuples():
            t = pd.Timestamp(r.paid_at)
            i, j = recorded.index.searchsorted([t-pd.Timedelta(minutes=30), t])
            cost = float(Decimal(r.rate)*Decimal(r.payment_mark))
            cash.iloc[i:j] = -10000*cost/recorded.close.iloc[i:j]
        np.testing.assert_allclose(cash, recorded.funding, rtol=0, atol=1e-8)
    test = rows[rows.month > "2023-11"]
    pnl = test.score*(test.y+test.funding)-test.score.abs()*(7+5*test.exit/test.close)
    net = pnl.sum()/test.score.abs().sum()
    np.testing.assert_allclose(net, meta["intervals"]["base"]["value"], rtol=0, atol=1e-9)
    print(f"{len(rows)} ventanas verificadas, neto base {net:.6f} pb")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    verify(parser.parse_args().folder)
