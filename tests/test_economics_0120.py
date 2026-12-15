from decimal import Decimal as D, localcontext

import pytest

from quant_backtest.execution import ACCOUNTING_CONTEXT
from research import economics_0120 as econ
from research.um_0120 import START, END, DAY
from research.recover_0120 import HOUR
from research.study_0120 import Pick, Outcome


def examples(price=D(100), growth=D(0)):
    return [Outcome(Pick(f"A{i}USDT", D(i), D(5_000_000), D(10_000_000), i+1,
                         D(i+1), i//4+1), price, price*(1+growth), growth, "24h") for i in range(20)]


def test_equal_nominal_sides_rank_control_and_no_leverage():
    with localcontext(ACCOUNTING_CONTEXT):
        rows = examples()
        ls = econ.targets(rows, "momentum")
        assert [ls[r.pick.symbol] for r in rows] == [-625]*4 + [0]*12 + [625]*4
        assert sum(econ.targets(rows,"equal").values()) == 5000
        rank = econ.targets(rows, "centered")
        assert sum(rank.values()) == 0
        assert sum(map(abs, rank.values())) == 5000
        assert rank["A0USDT"] == -475 and rank["A19USDT"] == 475
        assert econ.targets([], "momentum") == {}


def test_fee_is_on_slipped_notional_and_charged_only_on_change():
    assert econ.frictions(D(1000)) == (D("0.20"), D("0.5001"))
    assert econ.frictions(D(-1000)) == (D("0.20"), D("0.4999"))
    assert econ.frictions(D(0)) == (0,0)


def test_funding_start_excluded_exit_included_and_real_interval_changes():
    t = START
    data = {t+i*HOUR:(t+i*HOUR+2, D(".001"), D(90)) for i in [0,4,8,12,16,20,24]}
    data[t+8*HOUR] = (t+8*HOUR, D("-.001"), None)
    costs = econ.carry(t, t+DAY, D(100), data)
    assert costs.known == D("-.45")
    assert costs.proxy == D("0.10")
    assert (costs.charges, costs.estimated, costs.missing) == (6, 1, 0)
    assert econ.carry(t, t+9*HOUR, D(100), data).charges == 2
    del data[t+16*HOUR]
    assert econ.carry(t, t+DAY, D(100), data).missing == 1
    with pytest.raises(ValueError):
        econ.carry(END-DAY, END, D(10), {})


def test_rotation_includes_drift_and_reversal_not_two_complete_roundtrips():
    carry = econ.Carry(D("-.1"), D(0), 3, 0, 0)
    p = econ.contribution(D(625), D(5), D(100), D(110), carry, False)
    assert p.quantity == D("6.25")
    assert p.gross == D("62.50") and p.funding == D("-.625")
    assert p.change == D(125) and p.turnover == 125
    rolled = econ.contribution(D(625), p.quantity, D(110), D(110), carry, False)
    assert rolled.turnover == pytest.approx(D("62.5"))
    reverse = econ.contribution(D(-625), D("6.25"), D(100), D(100), carry, False)
    assert reverse.turnover == 1250 and reverse.funding == D(".625")


def test_forced_or_last_exit_and_closed_members_pay_both_sides():
    zero = econ.Carry(D(0), D(0), 0, 0, 0)
    closed = econ.contribution(D(-625), D(0), D(100), D(80), zero, True)
    assert closed.close_change == 500 and closed.turnover == 1125
    assert closed.gross == 125
    assert closed.net == D("125")-D("1125")*D(".0007")+D("125")*D(".0000001")
    removed = econ.contribution(D(0), D("6.25"), D(80), D(80), zero, False)
    assert removed.gross == 0 and removed.turnover == 500
    assert removed.net == -sum(econ.frictions(D(-500)))


def test_hold_keeps_initial_units_and_cash_is_zero():
    days = [START, START+DAY]
    prices = {START:D(100), START+DAY:D(105), START+2*DAY:D(110)}
    result = econ.passive(days, prices)
    qty = D(10_000)/(D(100)*D("1.0002")*D("1.0005"))
    expected = qty*D(110)*D(".9998")*D(".9995") - D(10_000)
    assert sum(row["net"] for row in result if row["strategy"] == "btc_spot") == pytest.approx(expected)
    assert [r["net"] for r in result if r["strategy"] == "cash"] == [0,0]


def test_two_days_and_exit_to_cash_reconcile_turnover_including_funding():
    from quant_backtest.data import Candle
    from research.um import EPOCH, MS
    days = [START+DAY, START+2*DAY, START+3*DAY]
    rows = examples()
    markets, rates = {}, {}
    spot = {START+i*DAY: D(100) for i in range(5)}
    for r in rows:
        markets[r.pick.symbol] = {t:Candle(EPOCH+t*MS, p,p,p,p,D(50_000),D(5_000_000),9)
                                  for t,p in spot.items()}
        rates[r.pick.symbol] = {t:(t,D(".001") if r.pick.group==5 else D(0),D(100))
                                for d in days for t in [d+8*HOUR,d+16*HOUR,d+DAY]}
    journal = []
    results = econ.compare(days, dict.fromkeys(days[:2], rows), markets, rates, {}, spot, journal.append)
    ls = [x for x in results if x["strategy"]=="momentum"]
    assert [x["turnover"] for x in ls] == [5000,0,5000]
    assert [x["funding"] for x in ls] == [D("-7.5"),D("-7.5"),0]
    assert sum(x["net"] for x in ls) == -22
    assert all(x["exposure"]<=econ.CAPITAL for x in ls)
    assert sum(r[15] for r in journal if r[1]=="momentum") == -22
    with pytest.raises(ValueError):
        econ.compare(days[::2], {}, markets, rates, {}, spot, journal.append)


def test_leaving_extreme_before_a_settlement_is_an_open_exit_not_a_forced_close():
    from dataclasses import replace
    from types import SimpleNamespace
    day = START+DAY
    rows = examples()
    rows[8] = replace(rows[8], status="terminal", exit=D(5))
    price = SimpleNamespace(open=D(100),high=D(100),low=D(5),quote_asset_volume=D(1e7))
    market = {x.pick.symbol:{START:price,day:price} for x in rows}
    carry = dict.fromkeys(market,econ.EMPTY)
    records = []
    _, total = econ.rebalance(day,"momentum",rows,carry,{"A8USDT":D(1)},market,False,records.append)
    row = next(dict(zip(econ.LEDGER,r)) for r in records if r[2]=="A8USDT")
    assert row["status"] == "removed" and row["entry"] == row["exit"] == 100
    assert not total["forced"] and row["net"] == -sum(econ.frictions(D(-100)))


def test_attribution_combines_open_and_close_costs_by_symbol_only_for_momentum(tmp_path):
    from research.report_0120 import attribution, compressed
    path = tmp_path/"ledger.csv.gz"
    fields = ("symbol","strategy","target","change","close_change","gross","fees","slippage",
              "funding","proxy","net","charges","estimated","status","participation_bp")
    with compressed(path,fields) as write:
        write(["A","momentum",250,250,0,40,2,1,1,0,38,3,0,"24h",.5])
        write(["A","equal",250,250,0,40,2,1,1,0,38,3,0,"24h",.5])
        write(["A","momentum",0,-290,0,0,2,1,0,0,-3,0,0,"removed",.2])
        write(["B","momentum",-250,-250,200,50,2,1,0,-1,46,2,2,"terminal",.1])
    result = attribution(path).set_index("symbol")
    assert result.loc["A",["long_days","short_days","turnover","net"]].tolist() == [1,0,540,35]
    assert result.loc["B",["short_days","forced","estimated","net"]].tolist() == [1,1,2,46]
