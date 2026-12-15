from decimal import Decimal
import numpy as np
import pandas as pd
import pytest
from quant_backtest import microstructure as m

T = 1706918400000


def tape():
    return pd.DataFrame(dict(time=[T,T+1,T+2,T+60000],price=[10,10,11,11],
        qty=[1,3,4,5],is_buyer_maker=[False,True,False,True]))


def test_side_level_delta_and_tie_uses_lowest_price():
    bars, levels = m.reduce_prints(tape(),T)
    fp = m.footprint(levels,1)
    assert list(fp.price)==[10,11,11]
    assert list(fp.buy)==[1,4,0] and list(fp.sell)==[3,0,5]
    assert list(fp.delta)==[-2,4,-5]
    assert list(fp.imbalance)==[-1,1,-1]
    assert list(fp.poc)==[True,False,True]
    assert list(fp.share)==[.5,.5,1]
    assert list(bars.volume)==[8,5]
    assert list(m.footprint(levels,5).delta)==[-2,-1]


def test_block_edges_and_reproducibility():
    x=tape()
    a,b=m.reduce_prints(x,T)
    parts=[m.reduce_prints(z,T) for z in (x.iloc[:1],x.iloc[1:])]
    bars,levels=m.combine(parts)
    pd.testing.assert_frame_equal(a,bars)
    pd.testing.assert_frame_equal(m.footprint(b,15),m.footprint(levels,15))


@pytest.mark.parametrize("col,value",[("qty",0),("price",-1),("time",T-1),
    ("time",T+86400000),("qty",.00001),("is_buyer_maker","false")])
def test_invalid_trades_are_rejected(col,value):
    with pytest.raises(ValueError):
        m.reduce_prints(tape().assign(**{col:value}),T)


def test_reserve_and_invalid_frame():
    with pytest.raises(ValueError):
        m.reduce_prints(tape().assign(time=1735689600000),1735689600000)
    with pytest.raises(ValueError):
        m.footprint(m.reduce_prints(tape(),T)[1],3)


def test_reconciliation_is_minute_by_minute():
    bars,_=m.reduce_prints(tape(),T)
    bad=bars.copy()
    bad["volume"]=[7,6]
    with pytest.raises(ValueError):
        m.reconcile(bars,bad)
    assert m.reconcile(bars,bad,strict=False)["volume"]==2


def test_flow_is_prefix_invariant_and_uses_prior_volume():
    x=tape()
    data=pd.concat([x.iloc[:3].assign(time=T+i*60000) for i in range(25)])
    data.loc[data.time==T+20*60000,"qty"]*=2
    b,l=m.reduce_prints(data,T)
    before=m.features(b,m.footprint(l,1),T,1)
    assert list(before.cvd[:3])==[2,4,6]
    assert before.iloc[0].vwap==pytest.approx(10.5)
    assert np.isnan(before.iloc[19].relative_volume)
    assert before.iloc[20].relative_volume==2
    assert before.iloc[20].relative_delta==.25
    data.loc[data.time==T+24*60000,"price"]=42
    c,p=m.reduce_prints(data,T)
    after=m.features(c,m.footprint(p,1),T,1)
    pd.testing.assert_frame_equal(before.iloc[:-1],after.iloc[:-1])


def test_interest_is_delayed_and_standardized_against_past_only():
    stamps=np.arange(25)*300000+T
    v=pd.Series(np.arange(25)*10.+100)
    x=m.interest(stamps,v,np.arange(25)+1.)
    assert x.iloc[1].available==stamps[2] and x.iloc[1].oi_change==10
    assert x.iloc[1].oi_return==pytest.approx(.1)
    assert x.iloc[1].quadrant=="P+ OI+"
    assert np.isnan(x.iloc[20].oi_z) and np.isfinite(x.iloc[21].oi_z)
    assert m.asof(pd.Series([T+599999,T+600000]),x).oi.tolist()==[100,110]
    with pytest.raises(ValueError):
        m.interest(stamps[::2],v[::2],np.arange(13))


def test_quotes_must_be_strictly_later_on_both_clocks():
    t=T+60000
    x=pd.DataFrame(dict(transaction_time=[t-1,t,t+3,t+7,t+8,t+62001],
        event_time=[t+1,t+2,t+4,t+8,t+9,t+62002],best_bid_price=[99]*6,
        best_ask_price=[100,100,98,101,102,101],best_ask_qty=[2]*6,best_bid_qty=[3]*6))
    out,bad=m.post_quotes(x,T)
    assert bad==1 and len(out)==1 and out.iloc[0].transaction_time==t+7
    assert out.iloc[0].spread_bp==pytest.approx(200)
    assert out.iloc[0].buy_cost_bp==pytest.approx(100)
    assert out.iloc[0].sell_cost_bp==pytest.approx(100)


def test_structural_pivot_waits_for_two_right_bars():
    data=pd.concat([tape().iloc[:1].assign(time=T+i*60000,price=p)
                    for i,p in enumerate([10,9,8,9,10,11])])
    bars,l=m.reduce_prints(data,T)
    x=m.features(bars,m.footprint(l,1),T,1)
    assert pd.isna(x.iloc[3].support) and x.iloc[4].support==8
