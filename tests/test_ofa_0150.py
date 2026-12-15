from decimal import Decimal as D
import pandas as pd
import pytest
from research import ofa_0150 as ofa


def series():
    # Pivot at bar 18 becomes active at bar 20. Contact 21, confirmation 22.
    a=pd.DataFrame(dict(open=[101]*23,high=[102]*23,low=[100.5]*23,close=[101]*23,
                        volume=[10]*23,buy=[5]*23),dtype=float)
    a.loc[18,"low"]=100
    a.loc[21]=[101,101.2,100.05,100.9,15,4.5]
    a.loc[22]=[101,102,101,101.3,10,4]
    return a


def scan(a):
    return ofa.scan("BTCUSDT","2023-11-01",a)[0]


def test_confirmation_is_later_than_contact_and_needs_prior_level():
    a=series()
    r,=scan(a.iloc[:-1])
    assert r["near"] and r["confirmed"] is None
    event,=scan(a)
    assert event["confirmed"] and event["minute"]==105
    a.loc[22,"close"]=101.2
    assert not scan(a)[0]["confirmed"]
    a.loc[18,"low"]=100.5
    assert not scan(a)[0]["near"]


def test_short_is_symmetric():
    a=series()
    a[["open","close","high","low"]]=200-a[["open","close","low","high"]].to_numpy()
    a.buy=a.volume-a.buy
    r,=scan(a)
    assert r["side"]=="short" and r["near"] and r["confirmed"]


@pytest.mark.parametrize("col,value",[("volume",14.99),("buy",4.501),("close",100.6),("low",100.051)])
def test_boundaries_are_inclusive_but_not_relaxed(col,value):
    a=series()
    a.loc[21,col]=value
    assert not any(r["near"] and r["role"]=="pressure" for r in scan(a))


def test_quarter_boundary_and_positive_quantity():
    levels=pd.DataFrame(dict(price=[100,101,102,103,104],buy=[1,0,99,6,0],sell=[0,3,99,0,2]))
    assert ofa.quarter(levels,100,104,"long")==(1,3,True)
    assert ofa.quarter(levels,100,104,"short")==(6,2,True)
    assert not ofa.quarter(levels.iloc[2:3],100,104,"long")[2]


def row(day,minute,role="pressure",side="long",symbol="BTCUSDT"):
    return dict(day=day,symbol=symbol,minute=minute,side=side,role=role,near=True,
                confirmed=True,extreme=role=="pressure")


def test_recent_neutral_control_and_no_reuse():
    a=[row("2023-11-01",100,"neutral"),row("2023-11-02",100,"neutral"),
       row("2023-11-03",100),row("2023-11-03",125,side="short"),row("2023-11-04",100)]
    out=ofa.match(a[::-1])
    assert [r["status"] for r in out]==["paired","overlap","paired"]
    assert out[0]["control_day"]=="2023-11-02" and out[2]["control_day"]=="2023-11-01"


def test_no_control_across_symbol_side_block_future_or_28_day_limit():
    a=[row("2023-11-01",100,"neutral"),row("2023-11-29",350,"neutral"),
       row("2023-11-29",100,"neutral","short"),row("2023-11-29",100,"neutral",symbol="ETHUSDT"),
       row("2023-11-30",100),row("2023-11-30",115,"neutral"),row("2023-11-30",1400)]
    assert [r["status"] for r in ofa.match(a)]==["unmatched","censored"]


def test_no_signal_without_extreme_level_or_confirmation():
    a=row("2023-11-01",100)
    assert ofa.match([a|{k:False} for k in ("near","confirmed","extreme")])==[]
