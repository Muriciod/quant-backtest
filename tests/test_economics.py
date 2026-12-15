from datetime import UTC, datetime, timedelta
from decimal import Decimal as D

import pytest

from quant_backtest.data import Candle, MarketData
from quant_backtest.engine import run_backtest
from quant_backtest.execution import ExecutionCosts
from quant_backtest.sizing import Protection
from quant_backtest.strategies import Signal


def run(*rows, costs=ExecutionCosts(), bars=3, stop=95, **limits):
    start = datetime(2024, 1, 1, tzinfo=UTC)
    step = timedelta(minutes=15)
    candles = tuple(Candle(start+i*step, D(o), D(h), D(l), D(o), D(1))
                    for i, (o, h, l) in enumerate(((99, 102, 96), *rows)))
    market = MarketData("X", step, candles, "")

    class Once:
        def on_close(self, bar, account):
            return Protection(D(stop), D(2), bars, **limits) if bar.timestamp == start else Signal.HOLD

    return market, run_backtest(market, Once(), initial_cash=D(10000), costs=costs)


def test_exact_target_economics_and_realized_costs():
    # Compra a 100 + 1, venta al objetivo de 110 menos 2,20. Stop da 93,10.
    _, result = run((100, 111, 98), costs=ExecutionCosts(100, 200, 0))
    trade, = result.trades
    e = trade.entry.economics
    assert e.risk == pytest.approx(D(25))
    assert e.gross_rr == 2
    assert e.entry_cost == pytest.approx(D(25)/D("7.9"))
    assert e.target_exit_cost == pytest.approx(D(55)/D("7.9"))
    assert e.stop_exit_cost == pytest.approx(D("47.5")/D("7.9"))
    assert e.cost_r == pytest.approx(D("3.2")/D("7.9"))
    assert e.net_rr == pytest.approx(D("6.8")/D("7.9"))
    assert e.break_even == pytest.approx(D(101)/D(".98"))
    assert e.target_profit == pytest.approx(trade.net_pnl)


def test_rejection_before_range_and_without_debit():
    results = [run(row, costs=ExecutionCosts(100, 200, 0), max_cost_r=D(".4"))[1]
               for row in ((100, 110, 99), (100, 500, 1))]
    assert results[0].orders == results[1].orders
    order, = results[0].orders
    assert order.status == "rejected" and order.reason == "cost_limit"
    assert order.economics.cost_r > D(".4") and order.fill is None
    assert results[0].equity[-1].cash == 10000 and not results[0].trades


def test_tight_target_loss_and_optional_rr_filter():
    opts = dict(costs=ExecutionCosts(10, 12, 5), stop="99.9")
    _, result = run((100, 101, 100), **opts)
    t, = result.trades
    assert t.exit.reason == "target" and t.net_pnl < 0
    assert t.entry.economics.break_even > t.entry.target
    assert t.entry.economics.target_profit == pytest.approx(t.net_pnl)
    _, filtered = run((100, 101, 100), min_net_rr=D(0), **opts)
    assert filtered.orders[0].reason == "reward_limit"


def test_cost_boundary_and_validation():
    _, result = run((100, 111, 97), max_cost_r=D(0), min_net_rr=D(2))
    assert result.trades[0].entry.economics.cost_r == 0
    with pytest.raises(ValueError):
        run((100, 101, 97), max_cost_r=D("-0.01"))


def test_excursions_use_only_prices_before_exit():
    from quant_backtest.economics import excursions
    market, result = run((100, 106, 98), (103, 108, 96), (101, 150, 80))
    x = excursions(market, result.trades[0])
    assert x.mfe_r == D("1.6") and x.mae_r == 1
    assert (x.mfe_minutes_upper, x.mae_minutes_upper) == (30, 45)
    assert x.capture == D("-.625")
    assert x.censored and result.trades[0].exit.ambiguous


def test_time_exit_does_not_include_range_and_gap_is_instant():
    from quant_backtest.economics import excursions
    for price, adverse, capture in [(107, D(".4"), D(1)), (90, D(2), D("-2.5"))]:
        market, result = run((100, 104, 98), (price, 200, 1), bars=1)
        x = excursions(market, result.trades[0])
        assert not x.censored and x.mae_r == adverse and x.capture == capture
        assert (x.mfe_minutes_upper, x.mae_minutes_upper) == (15, 15)


def test_same_bar_no_favorable_excursion():
    from quant_backtest.economics import excursions
    market, result = run((100, 109, 93))
    x = excursions(market, result.trades[0])
    assert x.mfe_r == 0 and x.mfe_minutes_upper == 0 and x.capture is None
    assert x.mae_r == 1 and x.mae_minutes_upper == 15
