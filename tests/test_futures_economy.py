"""Importes de referencia calculados sin usar el simulador de Discovery Lab."""
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal as D
from types import SimpleNamespace

import numpy as np
import pytest

from quant_backtest.data import Candle, MarketData
from quant_backtest.execution import ExecutionCosts
from quant_backtest.perpetual import LinearPosition, funding_cash
from quant_terminal.discovery.futures.account import simulate
from quant_terminal.discovery.futures.panel import Payment
from quant_terminal.discovery.futures.funded import diagnose

T = datetime(2000, 1, 1, tzinfo=UTC)
H = timedelta(hours=1)


def flat(n=24, assets=("BTC",), payments=()):
    bars = tuple(Candle(T+i*H, *[D(100)]*4, D(30000), D(3000000)) for i in range(n))
    return SimpleNamespace(markets=tuple(MarketData(k+"USDT", H, bars, "ficticio") for k in assets),
                           marks=tuple(bars for _ in assets),
                           funding=tuple(dict(payments) for _ in assets))


def predict(panel, values):
    predictions = np.zeros((len(panel.markets[0].candles)-6, len(panel.markets)))
    for i, row in values.items():
        predictions[i] = row
    return predictions


@pytest.mark.parametrize("qty,rate,cash", [
    (2, ".0001", "-.02"), (-2, ".0001", ".02"), (2, "-.0001", ".02"), (-2, "-.0001", "-.02")
])
def test_flat_roundtrip_hand_checked(qty, rate, cash):
    p = LinearPosition(T, 10000, qty, 100, ExecutionCosts(5, 5, 2))
    assert funding_cash(qty, D(rate), 100) == D(cash)
    p.fund(T+H, D(rate), D(100))
    result = p.settlement(D(100))
    assert (result.gross, result.fees, result.slippage, result.net) == (0, D(".20"), D(".08"), D(cash)-D(".28"))
    assert not p.closed
    assert p.close(T+2*H, D(100)) == result


@pytest.mark.parametrize("lag", [0, 5])
def test_funding_at_reversal_belongs_to_incoming_or_outgoing_side(lag):
    payment = Payment(T+8*H+timedelta(milliseconds=lag), D(".0001"), D(100))
    p = flat(payments=[(8, payment)])
    result = simulate(p, 0, 24, predict(p, {2: -45, 6: 45}), 0, "base")
    short, long = result["trades"]
    assert short["exit"] == long["entry"] == 946713600
    assert D(short["qty"]) == -20 and D(long["qty"]) > 0
    assert len(short["payments"])+len(long["payments"]) == 1
    if lag:
        assert D(short["funding"]) == 0
        assert D(long["funding"]) == -D(long["qty"])*D(".01")
    else:
        assert D(short["funding"]) == D(".2") and D(long["funding"]) == 0
    assert D(short["gross"]) == D(long["gross"]) == 0
    assert D(short["fees"]) == D(2)
    assert D(short["spread"]) == D(short["slippage"]) == D(".4")


def test_known_gross_winner_loses_to_friction_and_sides_are_opposite():
    p = flat(assets=("BTC", "ETH"))
    changed = []
    for m in p.markets:
        b = replace(m.candles[6], open=D("100.1"), high=D("100.1"))
        changed.append(replace(m, candles=m.candles[:6]+(b,)+m.candles[7:]))
    p.markets = tuple(changed)
    r = simulate(p, 0, 24, predict(p, {0: [30, -30], 1: [30, 30]}), 0, "base")
    a, b = r["trades"]
    assert D(a["gross"]) > 0 > D(a["net"])
    assert D(b["gross"]) == -2 and D(b["net"]) < -2
    assert D(a["entry_fill"]) == D("100.02") and D(b["exit_fill"]) == D("100.12002")
    assert r["metrics"]["count"] == 2 and r["veto"]["ocupada"] == 2
    assert r["curve"][-1][1] == pytest.approx(10000+float(D(a["net"])+D(b["net"])))
    assert r["metrics"]["win_rate"] == 0


def test_batch_scaling_and_crossing_on_mark_freezes_further_entries():
    p = flat(assets=("BTC", "ETH", "NEAR", "AVAX", "LINK"))
    p.marks = tuple(b[:3]+(replace(b[3], open=D(106), close=D(106), high=D(106)),)+b[4:] for b in p.marks)
    r = simulate(p, 0, 24, predict(p, {0: -40, 5: 45}), 0, "base")
    quantities = [abs(D(t["qty"])) for t in r["trades"]]
    assert len(set(quantities)) == 1 and len(quantities) == 5 and sum(quantities)*100 < 9800
    assert all(t["exit"] == 946699200 for t in r["trades"])
    assert r["metrics"]["risk"] and r["metrics"]["max_exposure"] > 1
    assert r["veto"]["riesgo"] == 5 and r["breaches"][0]["reason"] == "exposición"
    assert r["metrics"]["drawdown"] > .05


def test_illiquid_or_tied_estimates_hold_cash_without_inventing_accuracy():
    p = flat()
    m, = p.markets
    p.markets = (replace(m, candles=(replace(m.candles[0], quote_asset_volume=D(1999999)),)+m.candles[1:]),)
    r = simulate(p, 0, 24, predict(p, {0: 100, 1: -26, 2: 26}), 10, "base")
    assert r["veto"] == {"liquidez": 1, "margen": 2, "empate": 15}
    assert not r["trades"] and r["metrics"]["net"] == 0
    assert r["metrics"]["expectancy"] is None and r["metrics"]["win_rate"] is None


def test_insolvent_short_cannot_restart():
    p = flat()
    p.marks = (p.marks[0][:3]+(replace(p.marks[0][3], open=D(800), high=D(800)),)+p.marks[0][4:],)
    with pytest.raises(ArithmeticError, match="insolvente"):
        simulate(p, 0, 24, predict(p, {0: -50, 8: 40}), 0, "base")


def test_proven_intrabar_insolvency_is_terminal_even_if_close_recovers():
    p = flat()
    p.marks = (p.marks[0][:3]+(replace(p.marks[0][3], high=D(800)),)+p.marks[0][4:],)
    with pytest.raises(ArithmeticError, match="insolvente"):
        simulate(p, 0, 24, predict(p, {0: -50, 8: 40}), 0, "base")


def test_simultaneous_reversals_are_invariant_to_the_order_of_markets():
    assets = ["BTC", "ETH", "NEAR", "AVAX", "LINK"]
    signs = [45, -44, 67, -90, 72]
    a, b = flat(assets=assets), flat(assets=assets[::-1])
    first = simulate(a, 0, 24, predict(a, {0: signs, 4: [-s for s in signs]}), 0, "base")
    second = simulate(b, 0, 24, predict(b, {0: signs[::-1], 4: [-s for s in signs[::-1]]}), 0, "base")
    assert first["metrics"] == second["metrics"] and first["path"] == second["path"]
    assert [(t["asset"], t["qty"]) for t in first["trades"]] == [
        (t["asset"], t["qty"]) for t in second["trades"]]
    assert first["metrics"]["count"] == 10


def test_drawdown_freeze_uses_the_mark_only_after_it_is_known():
    p = flat()
    p.marks = (p.marks[0][:3]+(replace(p.marks[0][3], low=D(50), close=D(50)),)+p.marks[0][4:],)
    result = simulate(p, 0, 24, predict(p, {0: 40, 5: 60}), 0, "base")
    assert result["trades"][0]["exit"] == 946699200
    assert result["metrics"]["count"] == 1 and result["breaches"][0]["event"] == "cierre"
    assert result["breaches"][0]["reason"] == "caída"


def test_payment_after_entry_is_ordered_by_actual_milliseconds():
    p = flat(assets=("BTC", "ETH"))
    p.funding = ({8: Payment(T+8*H+timedelta(milliseconds=1), D(".45"), D(100))},
                 {8: Payment(T+8*H+timedelta(milliseconds=5), D("-.45"), D(100))})
    result = simulate(p, 0, 24, predict(p, {6: 40}), 0, "base")
    assert result["metrics"]["risk"] and result["metrics"]["drawdown"] > .08
    assert result["metrics"]["funding"] == 0
    assert result["trades"][0]["exit"] == 946717200


def test_delay_excludes_out_of_window_and_proxy_stress_is_signed_once():
    p = flat(payments=[(8, Payment(T+8*H, D("-.001"), None))])
    forecasts = predict(p, {3: -99, 17: 60})
    r = simulate(p, 0, 24, forecasts, 0, "delay")
    trade, = r["trades"]
    assert trade["entry"] == 946706400 and trade["exit"] == 946720800
    assert D(trade["funding"]) == -2 and r["metrics"]["proxy_count"] == 1
    assert r["metrics"]["proxy_uncertainty"] == pytest.approx(.002)
    assert simulate(p, 0, 24, forecasts, 0, "free")["metrics"]["net"] == 0


def test_single_extreme_proves_failure_joint_bound_only_marks_uncertainty():
    a = flat(assets=("BTC", "ETH"))
    a.marks = tuple(b[:3]+(replace(b[3], low=D(88)),)+b[4:] for b in a.marks)
    r = simulate(a, 0, 24, predict(a, {0: 40}), 0, "base")
    assert diagnose(r["path"])["state"] == "indeterminate"
    b = flat()
    b.marks = (b.marks[0][:3]+(replace(b.marks[0][3], low=D(75)),)+b.marks[0][4:],)
    r = simulate(b, 0, 24, predict(b, {0: 40}), 0, "base")
    assert diagnose(r["path"])["state"] == "breach"


def test_funded_limit_equality_day_reset_priority_and_configurable_target():
    day = 946684800
    path = [[day+i*3600, "10000", "10000", "10000", "10000", 0] for i in range(24)]
    path[23] = [day+23*3600, "10000", "10000", "10000", "10800", 1]
    assert diagnose(path)["state"] == "pending"
    assert diagnose(path, {"days": 1})["state"] == "met"
    path.append([day+86400, "10800", "10400", "10400", "10700", 0])
    assert diagnose(path)["breach"] == "diaria"
    path[-1] = [day+86400, "10800", "9200", "9200", "9300", 0]
    assert diagnose(path)["breach"] == "total"
    assert diagnose(path)["total_margin"] == 0
    with pytest.raises(ValueError):
        diagnose(path, {"daily_pct": 0})


def test_funded_pending_in_cash_and_ambiguous_before_target():
    day = 946684800
    path = [[day+i*3600, "10000", "10000", "10000", "10000", 0] for i in range(120)]
    assert diagnose(path)["days"] == 0 and diagnose(path)["distance"] == 800
    for i in range(0,120,24):
        path[i][-1] = 1
    path[-1][4] = "10800"
    assert diagnose(path)["state"] == "met"
    path[0][2] = "9400"
    assert diagnose(path)["state"] == "indeterminate"
    assert diagnose(path)["ambiguous"] == day
