from datetime import timedelta
from decimal import Decimal as D, localcontext

import pytest

from research import pair_0130 as pair
from research.um import H, START, END
from quant_backtest.execution import ACCOUNTING_CONTEXT
from quant_backtest.data import Candle

T=START+H


def book(prices=None, payments=None, volume=1e8):
    prices=prices or {}
    def candle(i,p,h):
        return Candle(T+i*H,D(p),D(h),D(p),D(p),D(1),D(volume),1)
    spot,perp,mark={},{},{}
    for i in range(-1,27):
        s,f,m,high=prices.get(i,(100,100,100,100))
        spot[T+i*H]=candle(i,s,s)
        perp[T+i*H]=candle(i,f,f)
        mark[T+i*H]=candle(i,m,high)
    rates={T+i*H:(T+i*H+timedelta(milliseconds=3),D(rate),D(price) if price else None)
           for i,(rate,price) in (payments or {}).items()}
    return spot,perp,mark,mark,rates


def run(data,mode="base"):
    with localcontext(ACCOUNTING_CONTEXT):
        rows,payments=[],[]
        result=pair.cycle(T,1,D(10000),mode,data,rows.append,payments.append)
    return result,rows,payments


def test_aligned_pair_four_costs_and_pnl_cancel():
    result,rows,_=run(book({24:(110,110,110,110)}))
    q=result["q"]
    assert q==pytest.approx(D(4000)/D("100.12002"))
    assert result["spot_pnl"]==pytest.approx(10*q)
    assert result["perp_pnl"]==pytest.approx(-10*q)
    assert result["fees"]==pytest.approx(q*(D("100.02")*D(".001")+D("109.978")*D(".001")
                                           +D("99.98")*D(".0005")+D("110.022")*D(".0005")))
    assert result["slip"]==pytest.approx(q*D(".084"))
    assert result["end"]==pytest.approx(D(10000)-result["fees"]-result["slip"])
    assert rows[0]["delta"]==0 and rows[-1]["gross"]==0
    assert rows[-1]["equity"]==result["end"]


def test_basis_is_not_spot_profit_and_mark_values_future():
    result,rows,_=run(book({2:(102,104,105,105),24:(104,107,107,107)}))
    assert result["basis_pnl"]==pytest.approx(-3*result["q"])
    assert rows[2]["basis"]==2 and rows[2]["mark"]==105
    assert rows[2]["equity"]==pytest.approx(D(10000)-3*result["q"]-rows[2]["costs"])


def test_positive_negative_and_estimated_payments_are_separate():
    data=book(payments={7:(".001",110),15:("-.0005",None)})
    data[-1][T]=(T,D(".02"),D(100))
    result,_,cash=run(data)
    assert len(cash)==2 and result["estimated"]==1
    assert result["received"]==pytest.approx(result["q"]*D(".11"))
    assert result["paid"]==pytest.approx(result["q"]*D(".05"))
    assert result["funding"]==pytest.approx(result["q"]*D(".06"))


def test_unsupported_high_exits_next_open_even_if_spot_won():
    result,rows,_=run(book({4:(150,150,100,150)}))
    assert result["exit"]==T+5*H and result["deficit"]>1900
    assert result["transfer"]==2000 and rows[4]["reserve"]==2000
    assert rows[5]["reserve"]==0
    assert result["status"]=="deficit"


def test_opening_gap_cannot_cause_execution_at_same_open():
    result,rows,_=run(book({4:(150,150,150,150)}))
    assert rows[4]["deficit"]>0
    assert result["exit"]==T+5*H


def test_halt_not_imputed_and_short_closes_first_if_necessary():
    data=book({3:(100,100,100,150)})
    data[0][T+4*H]=None
    result,rows,_=run(data)
    assert rows[4]["equity"] is None and rows[4]["gross"] is None
    assert result["short_exit"]==T+4*H and result["spot_exit"]==T+5*H


def test_rejecting_delayed_short_requires_a_later_spot_sale():
    result,rows,_=run(book({1:(100,160,160,160)}),"lag")
    assert result["status"]=="cancelled" and result["exit"]==T+2*H
    assert not result["perp_fees"] and result["spot_fees"]>0


def test_future_price_does_not_size_or_reject_an_earlier_entry():
    a,r,_=run(book())
    b,s,_=run(book({12:(120,120,120,120)}))
    assert r[:12]==s[:12] and a["q"]==b["q"]
    assert b["transfer"]>0 and b["deficit"]==0


def test_asynchronous_leg_only_uses_the_price_when_available():
    a,rows,_=run(book({1:(100,101,101,101),25:(100,102,102,102)}),"lag")
    b,_,_=run(book(),"lag")
    assert a["q"]==b["q"] and rows[0]["delta"]==a["q"]
    assert rows[-2]["delta"]==pytest.approx(-a["q"])
    assert a["lag_pnl"]==pytest.approx(-a["q"])
    assert a["exit"]==T+25*H


def test_decline_liquidity_without_using_future_hour():
    data=book(volume=100000)
    result,_,_=run(data)
    assert result["status"]=="rejected" and result["end"]==10000
    assert result["entry_bp"]>10 and result["pnl"]==0


def test_exit_warns_but_reduces_exposure_when_liquidity_drops():
    data=book()
    data[0][T+23*H]=book(volume=10000)[0][T+23*H]
    result,_,_=run(data)
    assert result["exit_alert"] and result["status"]=="closed"


def test_high_costs_and_negative_funding_reduce_equity():
    data=book(payments={7:(".0001",100)})
    base=run(data)[0]
    double=run(data,"cost2")[0]
    bad=run(data,"negative")[0]
    assert double["fees"]>base["fees"] and double["slip"]>base["slip"]
    assert bad["funding"]==-base["funding"] and bad["end"]<base["end"]


def test_cash_flow_after_opening_is_included_in_same_hour():
    result,_,cash=run(book(payments={0:(".01",100)}))
    assert len(cash)==1 and cash[0]["time"]>result["short_entry"]


def test_cash_flow_at_exit_is_included_before_closing():
    data=book()
    close=T+24*H
    data[-1][close]=(close,D("0.0001"),D(100))
    result,_,cash=run(data)
    assert result["short_exit"]==close and len(cash)==1
    assert result["funding"]==cash[0]["flow"]


def test_cash_flow_after_emergency_exit_is_excluded():
    result,_,cash=run(book({6:(100,100,100,150)},payments={7:(".01",100)}))
    assert result["short_exit"]==T+7*H and not cash


def test_budget_rounds_down_even_when_capital_is_reinvested():
    with localcontext(ACCOUNTING_CONTEXT):
        data=book({0:("3796.43","3799.50","3799.50","3799.50")})
        rows=[]
        pair.cycle(T,1,D("9385.230525521308050569896114412197"),"base",data,rows.append,print)
    assert rows[0]["free_margin"]>=0 and rows[0]["transfer"]==0


def test_guards_and_fixed_calendar():
    assert [len(pair.starts(n)) for n in (7,30,180)]==[91,23,4]
    assert max(pair.starts(180))+timedelta(days=180)<END
    with pytest.raises(ValueError):
        pair.cycle(END-H,1,D(10000),"base",book(),print,print)
