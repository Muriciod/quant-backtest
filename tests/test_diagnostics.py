from dataclasses import replace
from datetime import timedelta
from decimal import Decimal as D

import pytest

from quant_backtest.diagnostics import audit_account, event_counts, trade_sensitivity
from quant_backtest.engine import run_backtest
from quant_backtest.execution import ExecutionCosts
from quant_backtest.sizing import Sizing
from quant_backtest.strategies import Momentum, Signal
from quant_backtest.walk_forward import warm_indicators
from test_library import market
from test_sizing import Alternate


def test_counts_and_rejected_attempts():
    data = market([100] * 5)
    result = run_backtest(data, Alternate(), initial_cash=100, order_notional=100, costs=ExecutionCosts(10))
    audit = event_counts(result)
    assert audit["entry_signals"] == 5
    assert audit["entry_intents"] == 1
    assert audit["submitted"] == 4
    assert audit["rejections"] == 4
    assert audit["repeat_rejections"] == 3
    assert audit["expired"] == 1
    assert audit["first_rejection_cash"] == 100
    assert audit["blocked_bars"] == 4


def test_stress_concentration_and_censored_recovery():
    data = market([100, 100, 120, 100, 80, 100, 90, 100, 150, 100, 95])
    result = run_backtest(data, Alternate(), initial_cash=1000, order_notional=100)
    stats = trade_sensitivity(result)
    assert stats["top1_share"] == pytest.approx(50/70)
    assert stats["top10_share"] == 1
    assert stats["return_without_top1"] == pytest.approx(-0.015)
    assert stats["return_without_top3"] == pytest.approx(-0.035)
    assert stats["worst_loss_run"] == -30
    assert stats["return_repeat_worst_run"] == pytest.approx(0.005)
    # El máximo se mantiene en las horas 3 y 4. Se recupera en 9 y se mantiene en 10.
    assert stats["max_recovery_hours"] == 5
    assert stats["unrecovered_hours"] == 1


def test_ledger_check_detects_a_wrong_fill():
    data = market([12, 13, 9, 18])
    sizing = Sizing("budget", D("0.25"))
    costs = ExecutionCosts(10, 12, 5)
    result = run_backtest(data, Alternate(), initial_cash=1000, order_notional=100, sizing=sizing, costs=costs)
    assert audit_account(data, result, sizing, costs, D(100)) < 1e-20
    wrong = replace(result.orders[0], fill=replace(result.orders[0].fill, price=D(42)))
    with pytest.raises(ValueError):
        audit_account(data, replace(result, orders=(wrong, *result.orders[1:])), sizing, costs, D(100))


def test_walk_forward_uses_prior_bars_and_discards_pending_orders():
    train = market([1, 2, 3, 4])
    end = train.candles[-1].timestamp + train.interval
    test = market([5, 6, 1], end)
    strategy = Momentum(2)
    warm_indicators(strategy, train, test, 3, D(1000))
    result = run_backtest(test, strategy, initial_cash=1000, order_notional=500)
    assert result.orders[0].signal_bar == end
    assert result.orders[0].executed_at == end + train.interval
    assert result.equity[1].quantity == 0


@pytest.mark.parametrize("gap", [-1, 1])
def test_walk_forward_rejects_overlap_or_discontinuity(gap):
    train = market([1, 2, 3, 4])
    test = market([1, 2], train.candles[-1].timestamp + timedelta(hours=1 + gap))
    with pytest.raises(ValueError):
        warm_indicators(Momentum(2), train, test, 3, D(1000))
