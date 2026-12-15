from decimal import Decimal as D
import pandas as pd
import pytest
from research import costs_0150 as model

T=1700390400000


def quotes():
    return pd.DataFrame(dict(transaction_time=[T-1,T,T+8,T+20,T+2001],
        event_time=[T+2,T+3,T+9,T+21,T+2002],update_id=[1,2,3,4,5],
        best_bid_price=[99]*5,best_ask_price=[101]*5,best_ask_qty=[3]*5,best_bid_qty=[3]*5))


def test_earliest_quote_survives_block_order_and_delay():
    from research.study_0150 import earliest
    x=quotes()
    rows=earliest([x.iloc[3:],x.iloc[:3]],T,0)
    assert rows[T]["update_id"]==3
    assert earliest([x],T,8)[T]["update_id"]==4
    assert T not in earliest([x],T,50)


def test_latency_on_both_clocks_and_no_lookahead():
    x=quotes()
    assert model.pick(x,T,0)["update_id"]==3
    assert model.pick(x,T,8)["update_id"]==4
    assert model.pick(x,T,22) is None
    with pytest.raises(ValueError):
        model.pick(x,T,-1)


@pytest.mark.parametrize("side,entry,exit,sign",[("long",101,109,1),("short",99,111,-1)])
def test_spread_paid_once_and_signed_funding(side,entry,exit,sign):
    a=model.pick(quotes(),T,0)
    b=a|dict(best_bid_price=109,best_ask_price=111,event_time=T+1800009)
    flows=[(T+9,"0.50","100"),(T+1000,"0.001","105"),(T+1800010,"0.2","110")]
    r=model.evaluate(side,a,b,flows)
    q=D(100)/entry
    expected=q*(sign*(D(exit)-entry)-D(".0005")*(entry+exit)-sign*D(".105"))
    assert r["net_bp"]==pytest.approx(expected*100)
    assert r["cross_bp"]==pytest.approx(q*200)
    assert r["stress_bp"]<r["net_bp"]
    assert r["favorable"]==(sign==1)


def test_censor_instead_of_cherry_picking_a_deeper_quote():
    x=quotes()
    x.loc[2,"best_bid_qty"]=0
    a=model.pick(x,T,0)
    b=model.pick(quotes(),T,0)|dict(event_time=T+1800009)
    assert model.evaluate("long",a,b,[])["status"]=="size"
    assert model.evaluate("long",None,b,[])["status"]=="missing"
    assert model.evaluate("short",b|dict(event_time=T+9),b,[(T+1800009,".01",None)])["status"]=="mark"


def test_cannot_trade_crossed_book_or_exit_before_entry():
    a=model.pick(quotes(),T,0)
    assert model.evaluate("long",a,a,[])["status"]=="clock"
    assert model.evaluate("long",a,a|dict(event_time=T+1800009,best_bid_price=102),[])["status"]=="invalid"
