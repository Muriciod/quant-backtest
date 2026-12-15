"""Validación independiente en punto flotante contra recortes, sin importar el motor."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd

if __package__:
    from .verify_070 import candidates, reconstruct
else:
    from verify_070 import candidates, reconstruct


def check_path(t, bars, i, j):
    window = bars.iloc[i:j+1]
    opens = window.open.to_numpy()
    elapsed = np.arange(j-i+1)*15
    times = np.r_[elapsed, elapsed[1:], elapsed[-1]+15]
    hi = np.r_[opens, window.high.to_numpy()[:-1], t.exit_ref]
    lo = np.r_[opens, window.low.to_numpy()[:-1], t.exit_ref]
    scale = t.quantity/t.risk
    np.testing.assert_allclose([t.mfe_r,t.mae_r], [(hi.max()-t.opening)*scale,
                              (t.opening-lo.min())*scale], atol=1e-9)
    assert t.mfe_minutes_upper == times[hi == hi.max()].min()
    assert t.mae_minutes_upper == times[lo == lo.min()].min()


def support(bars):
    hourly = bars.resample("1h").agg({"high":"max","low":"min","close":"last"})
    top, bottom = np.inf, -np.inf
    up = False
    prices = hourly.to_numpy()
    stop = np.full(len(bars), np.nan)
    for j, (_, _, close) in enumerate(prices):
        if close > top:
            up, top = True, np.inf
        if close < bottom:
            up, bottom = False, -np.inf
        if j >= 4:
            window = prices[j-4:j+1]
            other = window[[0,1,3,4]]
            if window[2,0] > max(other[:,0]):
                top = window[2,0]
            if window[2,1] < min(other[:,1]):
                bottom = window[2,1]
        if up and np.isfinite(bottom):
            stop[j*4+3:j*4+7] = bottom
    return stop


def continuation(prices, mask, stops, rates, filtered):
    fe, fx, slip = rates
    free = 0
    for index in np.flatnonzero(mask & (prices[:,2] > stops)):
        if index < free or index%96 >= 94:
            continue
        i = index+1
        stop, o = stops[index], prices[i,0]
        if o <= stop:
            yield i, None, "invalid_stop", stop, None
            continue
        target = round(3*o-2*stop,8)
        buy, factor = o*(1+slip)*(1+fe), (1-slip)*(1-fx)
        loss = buy-stop*factor
        if filtered and (buy-o+target*(1-factor)) > .25*loss:
            yield i, None, "cost_limit", stop, None
            continue
        assert not filtered or target*factor-buy >= 1.25*loss
        end = min(i+32,i//96*96+95)
        for j in range(i,end+1):
            p, high, low = prices[j]
            if p <= stop or p >= target:
                reason, x = ("stop_gap",p) if p <= stop else ("target_gap",target)
            elif j == end:
                reason, x = "time",p
            elif low <= stop:
                reason, x = "stop",stop
            elif high >= target:
                reason, x = "target",target
            else:
                continue
            free = j
            yield i, j, reason, stop, x
            break


def verify(folder):
    reg = json.loads((folder/"registration.json").read_text())
    for path, expected in reg["sha256"].items():
        assert sha256(Path(path).read_bytes()).hexdigest() == expected, path
    if not reg["audit_only"]:
        assert (folder/"protocol.md").read_bytes() == Path("docs/protocolo-0.8.0.md").read_bytes()
    trades = pd.read_csv(folder/"trades.csv",parse_dates=["entry_at","exit_bar"])
    orders = pd.read_csv(folder/"orders.csv",parse_dates=["attempted_at"])
    comparison = pd.read_csv(folder/"comparison.csv")
    halves = pd.read_csv(folder/"periods.csv")
    np.testing.assert_allclose(halves.realized_pnl, halves.net_pnl, atol=1e-8)
    assert len(halves) == 4*len(comparison)
    assert len(comparison) == (18 if reg["audit_only"] else 30)
    assert len(trades[trades.setup.isin(list("ABC"))]) == 13557
    groups = trades.groupby(["symbol","setup","scenario"])
    buys = orders[orders.side=="buy"].groupby(["symbol","setup","scenario"])
    for symbol in ("BTC","ETH"):
        path = Path("results/order-flow-0.5.0/inputs")/f"{symbol}USDT_2023-03-25_2025-01-01.csv"
        assert sha256(path.read_bytes()).hexdigest() == reg["sources"][symbol+"/USDT"]
        bars = pd.read_csv(path,index_col="timestamp",parse_dates=True)
        assert bars.index.equals(pd.date_range("2023-03-25",periods=62208,freq="15min",tz="UTC"))
        masks = candidates(bars)
        stops = support(bars)
        prices = bars[["open","high","low"]].to_numpy()
        for account in comparison[comparison.symbol == symbol].itertuples():
            name, label = account.setup, account.scenario
            key = symbol,name,label
            group = groups.get_group(key)
            rates = np.array({"base":(10,12,5),"reduced":(2,2,1),"stress":(25,25,20)}[label])/10000
            fe,fx,s = rates
            if name in masks:
                expected = [(i,j,None,stop,x) for i,j,o,x,stop,target,amb in reconstruct(bars,masks[name])]
            else:
                assert name in ("D","D0")
                expected = list(continuation(prices,masks["A"].to_numpy(),stops,rates,name=="D"))
            cash = 10000.
            rows = iter(group.itertuples())
            for order,(i,j,reason,stop,x) in zip(buys.get_group(key).itertuples(),expected,strict=True):
                assert order.attempted_at == bars.index[i] and abs(order.stop-stop)<1e-8
                if j is None:
                    assert order.reason == reason and order.status == "rejected"
                    continue
                t = next(rows)
                assert order.status == "filled" and t.buy_id == order.id
                assert bars.index[i] == t.entry_at and bars.index[j] == t.exit_bar
                assert reason is None or reason == t.reason
                o = prices[i,0]
                unit, factor = o*(1+s)*(1+fe), (1-s)*(1-fx)
                loss = unit-stop*factor
                q = min(.0025*cash/loss,cash/unit)
                net = q*(x*factor-unit)
                goal = 3*o-2*stop
                np.testing.assert_allclose(
                    [t.entry_price,t.exit_price,t.quantity,t.risk,t.net_pnl,t.net_r,t.gross_r,t.actual_cost_r,
                     t.break_even,t.net_rr,t.cost_r,t.target_profit],
                    [o*(1+s),x*(1-s),q,q*loss,net,net/(q*loss),(x-o)/loss,(x-o+unit-x*factor)/loss,
                     unit/factor,(goal*factor-unit)/loss,(unit-o+goal*(1-factor))/loss,q*(goal*factor-unit)],
                    atol=1e-8,rtol=1e-10)
                check_path(t,bars,i,j)
                cash += net
            assert next(rows,None) is None and abs(cash-account.cash_final)<1e-7
            assert account.total_trades == len(group)
            assert abs(group.net_r.mean()-account.expectancy_r)<1e-9
        print(symbol, len(trades[trades.symbol==symbol]), "operaciones verificadas")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    if not __debug__:
        parser.error("se requieren aserciones activas")
    verify(parser.parse_args().folder)
