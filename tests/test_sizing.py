from decimal import Decimal as D
from dataclasses import replace
from fractions import Fraction as F

import pytest

from quant_backtest.engine import run_backtest
from quant_backtest.execution import ExecutionCosts
from quant_backtest.sizing import Sizing
from quant_backtest.strategies import Signal, BuyAndHold
from test_library import market


class Alternate:
    def on_close(self, candle, account):
        return Signal.EXIT if account.quantity else Signal.ENTER


@pytest.mark.parametrize("model", ["equity", "budget"])
@pytest.mark.parametrize("fraction", ["0.25", "0.50"])
def test_dynamic_sizing_reconciles_against_rational_cashflows(model, fraction):
    result = run_backtest(market([5, 100, 150, 200, 80]), Alternate(), initial_cash=1000,
                          order_notional=500, sizing=Sizing(model, D(fraction)),
                          costs=ExecutionCosts(100, 200, 100))
    cash = F(1000)
    for i, (opening, closing) in enumerate([(100, 150), (200, 80)]):
        buy, sell = result.orders[i * 2:i * 2 + 2]
        value = cash * F(fraction)
        if model == "budget":
            value /= F("1.01")
        quantity = value / (opening * F("1.01"))
        cash -= value * F("1.01")
        assert abs(F(buy.fill.quantity) - quantity) < F("1e-27")
        assert abs(F(result.equity[i * 2 + 2].equity) - (cash + quantity * opening)) < F("1e-27")
        cash += quantity * closing * F("0.99") * F("0.98")
        assert abs(F(result.equity[i * 2 + 3].cash) - cash) < F("1e-27")
    assert abs(F(result.equity[-1].realized_pnl) - cash + 1000) < F("1e-27")


def test_full_budget_keeps_entry_fee_inside_cash():
    common = dict(initial_cash=100, order_notional=500, costs=ExecutionCosts(10, 20, 5))
    result = run_backtest(market([10, 10]), BuyAndHold(), sizing=Sizing("budget", D(1)), **common)
    assert result.orders[0].fill and 0 <= result.equity[-1].cash < D("1e-28")
    result = run_backtest(market([10, 10]), BuyAndHold(), sizing=Sizing("equity", D(1)), **common)
    assert result.orders[0].reason == "insufficient_cash"


@pytest.mark.parametrize("model,weight", [("equity", 0), ("budget", 2), ("fixed", 1), ("x", 1), ("equity", True)])
def test_invalid_sizing(model, weight):
    with pytest.raises(ValueError):
        Sizing(model, weight)


def test_repeated_signals_are_distinct_attempts_and_one_intent():
    result = run_backtest(market([10] * 5), Alternate(), initial_cash=100, order_notional=101)
    assert result.signals == (Signal.ENTER,) * 5
    assert [o.intent_id for o in result.orders] == [1] * 5
    assert [o.status for o in result.orders] == ["rejected"] * 4 + ["expired"]
    assert all(o.requested_notional == 101 for o in result.orders)
    assert all(p.equity == 100 for p in result.equity)


def test_sizing_ignores_close_and_future_of_fill_bar():
    data = market([10, 12, 14])
    other = replace(data, candles=(data.candles[0], replace(data.candles[1], high=D(900), close=D(900)),
                                   replace(data.candles[2], open=D(1), low=D(1))))
    def simulate(series):
        return run_backtest(series, Alternate(), initial_cash=500, order_notional=100,
                            sizing=Sizing("budget", D(".5")), costs=ExecutionCosts(100, 100, 5))
    assert simulate(data).orders[0] == simulate(other).orders[0]
