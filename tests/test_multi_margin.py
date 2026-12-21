"""ASD-05. Importes calculados de antemano sobre velas ficticias."""
from decimal import Decimal as D

import numpy as np
import pytest

from quant_terminal.discovery.multi import margin


def case(n=24, quote=1_000_000, profile="flat10", exit="time"):
    f = {k: np.full((n, 5), 100.) for k in
         "open high low close mark_open mark_high mark_low mark_close".split()}
    for k, value in dict(quote=quote, atr=.1, funding=0, funding_mark=0, funding_delay_ms=0).items():
        f[k] = np.full((n, 5), float(value))
    return f, np.zeros((n, 5)), dict(step=60, horizon=2, profile=profile, exit=exit)


def run(f, pred, rule, scenario="base", detail=True):
    return margin.simulate(f, 0, len(pred), pred, rule, scenario, detail, 946684800000)


@pytest.mark.parametrize("leverage", [1, 2, 3, 5, 10])
@pytest.mark.parametrize("side", [1, -1])
def test_leverage_only_changes_margin_at_constant_quantity(leverage, side):
    f, pred, rule = case(profile=f"flat{leverage}")
    pred[0, 0] = side
    f["open"][4, 0] = f["high"][4, 0] = 102
    result = run(f, pred, rule, "free")
    trade, = result["trades"]
    assert D(trade["qty"]) == side * 10
    assert D(trade["gross"]) == D(trade["net"]) == side * 20
    assert float(trade["initial_margin"]) == pytest.approx(1000 / leverage)
    assert result["metrics"]["max_exposure"] == .1
    assert result["curve"][-1][1] == 10000 + side * 20
    compact = run(f, pred, rule, "free", False)
    assert compact["metrics"] == result["metrics"]
    assert compact["trajectory"] == result["trajectory"]
    assert run(f, np.roll(pred, 1, axis=1), rule, "free")["trajectory"] != result["trajectory"]


@pytest.mark.parametrize("lag", [0, 5])
def test_funding_on_midnight_reversal_belongs_to_one_side_only(lag):
    f, pred, rule = case(48)
    pred[20, 0], pred[22, 0] = -1, 1
    f["quote"][22, 0] = 1_000_200
    f["funding"][24, 0] = .0001
    f["funding_mark"][24, 0] = 101 if lag else 0
    f["funding_delay_ms"][24, 0] = lag
    r = run(f, pred, rule)
    short, long = r["trades"]
    assert short["exit"] == long["entry"] == 946771200
    assert D(short["qty"]) == -10 and D(long["qty"]) == 10
    assert D(short["funding"]) == (0 if lag else D(".1"))
    assert D(long["funding"]) == (D("-.101") if lag else 0)
    assert r["metrics"]["payments"] == 1 and r["metrics"]["proxy_count"] == int(not lag)
    assert D(r["metrics"]["fees_usdt"]) == 2
    assert D(r["metrics"]["spread_usdt"]) == D(r["metrics"]["slippage_usdt"]) == D(".4")
    assert D(r["metrics"]["net_usdt"]) == D("-2.901" if lag else "-2.7")
    long["entry_fill"] = "100"
    with pytest.raises(ArithmeticError):
        margin.verify(r, rule, "base")


def test_isolated_liquidation_uses_mark_then_traded_fill_and_keeps_deficit():
    f, pred, rule = case(quote=1_000_600)
    pred[0, 0] = pred[5, 0] = 1
    f["mark_low"][2, 0], f["low"][2, 0] = 92, 90
    r = run(f, pred, rule, "adverse")
    t, = r["trades"]
    assert D(t["qty"]) == 10
    assert D(t["exit_fill"]) == D("89.946")
    assert D(t["liquidation_fee"]) == D("13.4919")
    assert D(t["net"]) == D("-116.151948")
    assert D(t["deficit"]) == D("15.291468")  # La entrada ya descontó su comisión.
    assert r["metrics"]["liquidations"] == 1 and r["metrics"]["risk"]
    assert r["veto"]["riesgo"] == 1
    assert run(f, pred, rule, "base")["metrics"]["liquidations"] == 0
    assert run(f, pred, rule | {"profile": "cross10"}, "adverse")["metrics"]["liquidations"] == 0


def test_short_gap_and_mark_only_failure():
    f, pred, rule = case()
    pred[0, 0] = -1
    f["mark_high"][3, 0] = f["mark_open"][3, 0] = 114
    f["open"][3, 0] = f["high"][3, 0] = 112
    result = run(f, pred, rule)
    t, = result["trades"]
    assert t["exit"] == 946695600 and D(t["exit_ref"]) == 112
    assert result["metrics"]["liquidations"] == 1
    f["mark_high"][3, 0] = f["mark_open"][3, 0] = 100
    assert run(f, pred, rule)["metrics"]["liquidations"] == 0


def test_multiple_mark_extremes_are_a_bound_and_no_balance_floor():
    f, pred, rule = case(quote=9_000_000, profile="cross10")
    pred[0, :] = [1, 2, 3, 4, 5]
    f["atr"][:] = .01
    f["mark_low"][2, :] = 55
    f["low"][2, :] = 50
    r = run(f, pred, rule, "free")
    m = r["metrics"]
    assert 2 < m["max_exposure"] <= 3
    assert m["indeterminate"] and m["liquidations"] >= 4
    assert m["insolvent"] and D(m["capital_end_usdt"]) < 0
    assert r["trades"][0]["asset"] == "LINKUSDT"
    assert margin.maintenance(D(7000)) == 45 and margin.maintenance(D(5000)) == 25


def test_stop_first_gap_veto_and_cost_scenarios():
    f, pred, rule = case(exit="atr")
    pred[0, 0] = 1
    f["low"][2, 0], f["high"][2, 0] = 99, 101
    f["low"][3, 0] = f["open"][3, 0] = 98
    r = run(f, pred, rule)
    trade, = r["trades"]
    assert trade["ambiguous"] and D(trade["stop"]) == D("99.85")
    assert D(trade["exit_ref"]) == 98 and trade["reason"] == "stop"
    assert r["metrics"]["ambiguities"] == r["metrics"]["gaps"] == 1
    assert run(f, pred, rule, "delay")["trades"][0]["entry"] == 946695600
    assert D(run(f, pred, rule | {"step": 5})["trades"][0]["entry_fill"]) == D("100.05")
    assert D(run(f, pred, rule | {"step": 15}, "adverse")["trades"][0]["entry_fill"]) == D("100.12")
    f["mark_open"][2, 0] = f["mark_low"][2, 0] = 80
    assert run(f, pred, rule)["veto"]["margen"] == 1


def test_funded_cash_pending_five_days_to_target_and_intrabar_uncertainty():
    f, pred, rule = case(120, 4_000_000, "flat1")
    assert run(f, pred, rule)["funded"]["state"] == "pending"
    pred[::24, :2] = 1
    f["open"][4::24, :2] = f["high"][4::24, :2] = 110
    assert run(f, pred, rule, "free")["funded"]["at"] == 946684800 + 5*86400
    assert run(f, pred, rule, "free")["funded"]["state"] == "met"
    f["mark_low"][2, :2] = 88
    assert run(f, pred, rule, "free")["funded"]["state"] == "indeterminate"
    f["mark_low"][2, 0] = 60
    assert run(f, pred, rule, "free")["funded"]["breach"] == "total"


def test_invalid_mark_and_partition_are_never_traded():
    f, pred, rule = case()
    pred[-1, 0] = 1
    assert not run(f, pred, rule)["trades"]
    pred[0, 0] = 1
    f["mark_high"][2, 0] = np.nan
    with pytest.raises(ValueError):
        run(f, pred, rule)
    with pytest.raises(ValueError):
        run(f, pred, rule | {"profile": "iso20"})


def test_invalid_range_or_submillisecond_payment_refused():
    f, pred, rule = case()
    pred[0, 0] = 1
    f["mark_low"][2, 0] = 101
    with pytest.raises(ValueError):
        run(f, pred, rule)
    f["mark_low"][2, 0] = 100
    f["funding_delay_ms"][2, 0] = .5
    with pytest.raises(ValueError):
        run(f, pred, rule)


def test_opening_breach_and_later_orders_cannot_backdate():
    f, pred, rule = case(quote=5_000_000, profile="flat1")
    pred[0, 0] = 1
    f["mark_open"][3, 0] = f["mark_low"][3, 0] = 75
    original = run(f, pred, rule, "free")
    assert original["funded"]["at"] == 946684800 + 3*3600
    pred[6:, 1] = 1
    f["open"][9:, :] = f["high"][9:, :] = 150
    assert original["trades"][0] == run(f, pred, rule, "free")["trades"][0]


@pytest.mark.parametrize("empty", [2, 4])
def test_absent_print_is_flagged_at_close_without_rewriting_open_orders(empty):
    f, pred, rule = case()
    rule["step"] = 15
    pred[0, 0] = 1
    expected, = run(f,pred,rule)["trades"]
    f["quote"][empty,0] = 0
    result = run(f,pred,rule)
    observed, = result["trades"]
    assert observed == expected | dict(indeterminate=True)
    assert result["metrics"]["indeterminate"] == 1
    assert result["metrics"] == run(f,pred,rule,detail=False)["metrics"]
    assert result["funded"]["state"] == "indeterminate"
    assert result["events"][0]["at"] == 946684800 + (empty+1)*900
    f["quote"][0,0] = 0
    assert run(f,pred,rule)["veto"] == {"liquidez":1}
