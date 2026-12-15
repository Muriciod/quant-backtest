"""Control externo de ventanas, costos, relojes y archivos replicados."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd


def hourly_direction(bars):
    hours = bars.resample("1h").agg({"high":"max","low":"min","close":"last"})
    high = hours.high.shift(2)
    low = hours.low.shift(2)
    for k in (0,1,3,4):
        high = high.where(high>hours.high.shift(k))
        low = low.where(low<hours.low.shift(k))
    top, bottom, direction = np.inf,-np.inf,0
    states = []
    for c,h,l in zip(hours.close,high,low):
        if c>top:
            direction,top = 1,np.inf
        if c<bottom:
            direction,bottom = -1,-np.inf
        if np.isfinite(h):
            top = h
        if np.isfinite(l):
            bottom = l
        states.append(direction)
    # El índice de apertura solo conoce horas ya cerradas.
    return np.repeat([0,*states[:-1]],4)


def verify(folder, replica):
    files = {p.name:sha256(p.read_bytes()).hexdigest() for p in folder.iterdir()}
    assert files == {p.name:sha256(p.read_bytes()).hexdigest() for p in replica.iterdir()}
    registration = json.loads((folder/"registration.json").read_text())
    for path, digest in registration["sha256"].items():
        assert sha256(Path(path).read_bytes()).hexdigest() == digest
    assert (folder/"protocol.md").read_bytes() == Path("docs/protocolo-0.9.0.md").read_bytes()
    entries = pd.read_csv(folder/"entries.csv",parse_dates=["entry_at","control_at"])
    trades = pd.read_csv(folder/"trades.csv",parse_dates=["entry_at","exit_bar"])
    updates = pd.read_csv(folder/"stop_updates.csv",parse_dates=["effective_at"])
    pairs = pd.read_csv(folder/"paired.csv",parse_dates=["entry_at","original_exit","alternate_exit"])
    orders = pd.read_csv(folder/"orders.csv",parse_dates=["signal_at","executed_at"])
    summary = pd.read_csv(folder/"comparison.csv")
    keys = ["symbol","scenario","mode","policy"]
    assert len(summary)==36
    np.testing.assert_allclose(pairs.alternate_r-pairs.original_r,pairs.delta_r,atol=1e-12)
    assert (pairs.alternate_exit<=pairs.original_exit).all()
    np.testing.assert_allclose(trades.gross_r-trades.actual_cost_r,trades.net_r,atol=1e-12)
    for (symbol,scenario,mode,policy), frame in trades.groupby(keys):
        row, = summary[(summary.symbol==symbol)&(summary.scenario==scenario)&
                       (summary["mode"]==mode)&(summary.policy==policy)].itertuples()
        assert row.total_trades==len(frame)
        np.testing.assert_allclose([row.capital_final-10000,row.expectancy_r],
                                   [frame.net_pnl.sum(),frame.net_r.mean()],atol=1e-8)
    original = trades[(trades["mode"]=="full")&(trades.policy=="original")]
    fixed = trades[trades["mode"]=="fixed"]
    entry_fields = ["symbol","scenario","entry_at","opening","entry_price","quantity","stop","target","risk"]
    for _, frame in fixed.groupby("policy"):
        pd.testing.assert_frame_equal(frame[entry_fields].reset_index(drop=True),
                                      original[entry_fields].reset_index(drop=True))
    scheduled = orders[orders.reason=="structure_exit"]
    assert scheduled.executed_at.eq(scheduled.signal_at).all()
    for symbol in ("BTC","ETH"):
        path = Path("results/order-flow-0.5.0/inputs")/f"{symbol}USDT_2023-03-25_2025-01-01.csv"
        assert sha256(path.read_bytes()).hexdigest()==registration["sources"][symbol]
        bars = pd.read_csv(path,index_col="timestamp",parse_dates=True)
        assert bars.index.equals(pd.date_range("2023-03-25",periods=62208,freq="15min",tz="UTC"))
        volatility = np.log(bars.close).diff().rolling(16).std(ddof=0).shift()
        direction = hourly_direction(bars)
        trend = bars.close.iloc[15::16].diff()
        trend = np.repeat(np.r_[0,np.sign(trend.fillna(0).to_numpy()[:-1])],16)
        subset = entries[entries.symbol==symbol]
        for scenario, rates in registration["rates"].items():
            f0,f1,s = np.array(rates)/10000
            group = subset[subset.scenario==scenario]
            selected = group[group.match=="matched"].drop_duplicates(["entry_at","status"])
            assert not selected.duplicated(["status","control_at"]).any()
            i = bars.index.get_indexer(selected.entry_at)
            j = bars.index.get_indexer(selected.control_at)
            assert min(i)>=0 and min(j)>=0
            np.testing.assert_equal(trend[i],trend[j])
            np.testing.assert_equal(direction[i],direction[j])
            np.testing.assert_equal(trend[i],selected.trend.to_numpy())
            np.testing.assert_equal(direction[i],selected.structure.to_numpy())
            cut = group[group.match=="cutoff"]
            assert ((cut.entry_at+pd.Timedelta(hours=8))>pd.Timestamp("2025-01-01",tz="UTC")).all()
            for row in group[group.match!="cutoff"].itertuples():
                end = row.entry_at+pd.Timedelta(minutes=row.minutes-15)
                ratio = bars.at[end,"close"]/bars.at[row.entry_at,"open"]
                np.testing.assert_allclose([row.gross_bp,row.net_bp],
                     [10000*(ratio-1),10000*(ratio*(1-s)*(1-f1)/((1+s)*(1+f0))-1)],atol=1e-8)
                if row.match=="matched":
                    age = row.entry_at-row.control_at
                    assert 1 <= age.days <= 90 and age==pd.Timedelta(days=age.days)
                    vol_ratio = volatility.at[row.control_at]/volatility.at[row.entry_at]
                    assert .8 <= vol_ratio <= 1.25
                    end = row.control_at+pd.Timedelta(minutes=row.minutes-15)
                    control = 10000*(bars.at[end,"close"]/bars.at[row.control_at,"open"]-1)
                    np.testing.assert_allclose([row.control_gross_bp,row.delta_gross_bp],
                                               [control,row.gross_bp-control],atol=1e-8)
            prof = updates[(updates.symbol==symbol)&(updates.scenario==scenario)]
            target_trades = trades[(trades.symbol==symbol)&(trades.scenario==scenario)&(trades.policy=="profit")]
            for mode,frame in prof.groupby("mode"):
                by_id = target_trades[target_trades["mode"]==mode].set_index("buy_id")
                for entry_id, ladder in frame.groupby("entry_id"):
                    t = by_id.loc[entry_id]
                    assert ladder.stop.gt(t.stop).all() and (ladder.stop.diff().dropna()>0).all()
                    assert ladder.effective_at.gt(t.entry_at).all() and ladder.effective_at.le(t.exit_bar).all()
                    closes = bars.loc[ladder.effective_at-pd.Timedelta(minutes=15),"close"].to_numpy()
                    factor = (1-s)*(1-f1)
                    basis = t.entry_price*t.quantity*(1+f0)
                    marked = (closes*factor*t.quantity-basis)/t.risk
                    assert np.all(marked >= 1-1e-9)
                    implied = (ladder.stop*factor*t.quantity-basis)/t.risk
                    np.testing.assert_allclose(implied,marked-.75,atol=1e-8)
            trade_set = trades[(trades.symbol==symbol)&(trades.scenario==scenario)]
            prices = bars[["open","high","low"]].to_numpy()
            for t in trade_set.itertuples():
                i = bars.index.get_loc(t.entry_at)
                j = bars.index.get_loc(t.exit_bar)
                assert j>=i and t.entry_price>0 and t.risk>0
                if i+32<=len(bars):
                    np.testing.assert_allclose([t.mfe_8h_bp,t.mae_8h_bp],
                        [10000*(prices[i:i+32,1].max()/prices[i,0]-1),
                         10000*(1-prices[i:i+32,2].min()/prices[i,0])],atol=1e-8)
                else:
                    assert np.isnan(t.mfe_8h_bp)
                np.testing.assert_allclose(t.net_pnl,t.quantity*(t.exit_price*(1-f1)-t.entry_price*(1+f0)),
                                           atol=1e-8)
    print(f"{len(files)} archivos idénticos, {len(entries)} ventanas, {len(trades)} operaciones y {len(updates)} cambios de stop")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("replica",type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error("se requieren aserciones activas")
    verify(args.folder,args.replica)
