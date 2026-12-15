"""Control independiente del estudio oficial desde CSV. Ejecutar sin -O."""
import argparse
from hashlib import sha256
from pathlib import Path
import json
from xml.etree import ElementTree

import numpy as np
import pandas as pd


def candidates(bars):
    day = bars.index.normalize()
    v = bars.quote_asset_volume.groupby(day).cumsum()/bars.volume.groupby(day).cumsum()
    diff = bars.close-v
    reclaim = (diff.groupby(day).shift() <= 0) & (diff > 0) & (bars.low <= v)
    h = bars.resample("1h").agg({"high":"max", "low":"min", "close":"last"})
    high = h.high.shift(2)
    low = h.low.shift(2)
    for k in (0, 1, 3, 4):
        high = high.where(high > h.high.shift(k))
        low = low.where(low < h.low.shift(k))
    active_high = active_low = np.nan
    direction = 0
    changes, levels = [], []
    for c, top, bottom in zip(h.close, high, low):
        changes.append(c > active_high and direction == -1)
        if c > active_high:
            active_high, direction = np.nan, 1
        if c < active_low:
            active_low, direction = np.nan, -1
        if np.isfinite(top):
            active_high = top
        if np.isfinite(bottom):
            active_low = bottom
        levels.append(active_low)
    level = np.repeat(np.roll(levels, 1), 4)
    level[:4] = np.nan
    change = np.repeat(changes, 4)
    trend = np.repeat(bars.close.iloc[15::16].diff().to_numpy() > 0, 16)
    return {"A": reclaim & np.r_[[False]*15, trend[:-15]],
            "B": (bars.low < level) & (bars.close > level),
            "C": reclaim & np.r_[[False]*3, change[:-3]]}


def reconstruct(bars, mask):
    prices = bars[["open", "high", "low"]].to_numpy()
    available = 0
    for i in np.flatnonzero(mask):
        if i < available or i%96 >= 94:
            continue
        start = i+1
        stop = prices[i, 2]
        entry = prices[start, 0]
        assert entry > stop
        target = round(3*entry-2*stop, 8)
        end = min(start+16, i//96*96+95)
        for j in range(start, end+1):
            o, h, l = prices[j]
            ambiguous = False
            if o <= stop or o >= target:
                price = min(o, target)
                break
            if j == end:
                price = o
                break
            if l <= stop or h >= target:
                price = stop if l <= stop else target
                ambiguous = l <= stop and h >= target
                break
        available = j
        yield start, j, entry, price, stop, target, ambiguous


def verify(folder):
    registration = json.loads((folder/"registration.json").read_text())
    for path, digest in registration["sha256"].items():
        assert sha256(Path(path).read_bytes()).hexdigest() == digest, path
    for source in registration["sources"]:
        symbol = source["symbol"].split("/")[0]
        assert symbol in ("BTC", "ETH")
        filename = f"{symbol}USDT_2023-03-25_2025-01-01.csv"
        path = Path("results/order-flow-0.5.0/inputs")/filename
        assert sha256(path.read_bytes()).hexdigest() == source["sha256"]
        bars = pd.read_csv(path, index_col="timestamp", parse_dates=True)
        assert bars.index.equals(pd.date_range("2023-03-25", periods=62208, freq="15min", tz="UTC"))
        trades = pd.read_csv(folder/f"{symbol}-trades.csv", parse_dates=["entry_at","exit_bar"])
        stats = pd.read_csv(folder/f"{symbol}-summary.csv")
        orders = pd.read_csv(folder/f"{symbol}-orders.csv")
        assert len(orders) == 2*len(trades) and orders.status.eq("filled").all()
        assert len(stats) == 9
        for setup, mask in candidates(bars).items():
            expected = list(reconstruct(bars, mask))
            for label, rates in {"base":(10,12,5), "reduced":(2,2,1), "stress":(25,25,20)}.items():
                fe, fx, s = np.array(rates)/10000
                group = trades[(trades.setup==setup) & (trades.scenario==label)]
                cash = 10000.
                for t, (i, j, o, x, stop, target, ambiguous) in zip(group.itertuples(), expected, strict=True):
                    assert bars.index[i] == t.entry_at and bars.index[j] == t.exit_bar
                    assert t.ambiguous == ambiguous
                    unit = o*(1+s)*(1+fe)
                    loss = unit-stop*(1-s)*(1-fx)
                    qty = min(.0025*cash/loss, cash/unit)
                    net = qty*(x*(1-s)*(1-fx)-unit)
                    np.testing.assert_allclose([t.entry_price, t.exit_price, t.stop, t.target, t.quantity,
                                                t.risk, t.net_pnl, t.net_r, t.gross_pnl],
                                               [o*(1+s), x*(1-s), stop, target, qty, qty*loss,
                                                net, net/(qty*loss), qty*(x-o)], atol=1e-8, rtol=1e-10)
                    cash += net
                row, = stats[(stats.setup==setup) & (stats.scenario==label)].itertuples()
                assert row.total_trades == len(group) and abs(row.capital_final-cash)<1e-7
            print(symbol, setup, len(expected), "OK")
    for file in folder.glob("*.svg"):
        ElementTree.parse(file)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    if not __debug__:
        parser.error("se requieren aserciones activas")
    verify(parser.parse_args().folder)
