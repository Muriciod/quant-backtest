from datetime import UTC, datetime, timedelta
from decimal import Decimal as D

import pytest

from quant_backtest.data import Candle, MarketData
from quant_backtest.engine import run_backtest
from quant_backtest.execution import ExecutionCosts
from quant_backtest.strategies import Signal


def simulate(*rows, stop=95, bars=2, costs=ExecutionCosts(), **options):
    from quant_backtest.sizing import Protection

    class Once:
        def on_close(self, candle, account):
            if candle.timestamp == start:
                return Protection(D(stop), D(2), bars, **options)
            return Signal.HOLD

    start = datetime(2024, 1, 1, tzinfo=UTC)
    step = timedelta(minutes=15)
    candles = tuple(Candle(start+i*step, D(o), D(h), D(l), D(o), D(1))
                    for i, (o, h, l) in enumerate(((100, 101, 99), *rows)))
    return run_backtest(MarketData("X", step, candles, ""), Once(),
                        initial_cash=D(10000), costs=costs)


@pytest.mark.parametrize("high,low,reason,r,ambiguous", [
    (110, 95, "stop", -1, True), (112, 96, "target", 2, False),
    (109, 94, "stop", -1, False)])
def test_same_bar_protection(high, low, reason, r, ambiguous):
    result = simulate((100, high, low))
    trade, = result.trades
    assert trade.entry.fill.quantity == 5
    assert trade.entry.risk == 25 and trade.entry.target == 110
    assert (trade.exit.reason, trade.r_multiple, trade.exit.ambiguous) == (reason, r, ambiguous)
    assert trade.exit.intrabar and result.equity[-1].cash == 10000 + 25*r


@pytest.mark.parametrize("opening,reason,price", [(90, "stop_gap", 90), (112, "target_gap", 110)])
def test_known_open_precedes_range(opening, reason, price):
    trade, = simulate((100, 101, 96), (opening, 115, 85)).trades
    assert (trade.exit.reason, trade.exit.fill.price) == (reason, price)
    assert not trade.exit.ambiguous and not trade.exit.intrabar


def test_time_exit_ignores_later_range():
    trade, = simulate((100, 101, 96), (103, 115, 80), bars=1).trades
    assert (trade.exit.reason, trade.net_pnl) == ("time", 15)


def test_costs_and_cash_cap():
    result = simulate((100, 101, 94), costs=ExecutionCosts(100, 100, 100))
    trade, = result.trades
    # 101 * 1.01 - 95 * .99² = 8.9005
    assert abs(trade.entry.fill.quantity - D(25)/D("8.9005")) < D("1e-24")
    assert abs(trade.net_pnl+25) < D("1e-24")
    assert abs(trade.r_multiple+1) < D("1e-24")
    capped = simulate((100, 100, 100), stop="99.99", costs=ExecutionCosts(10, 0, 0))
    assert 0 <= capped.equity[-1].cash < D("1e-24")
    assert capped.orders[0].risk < 25


def test_invalid_open_expiry_and_limit():
    assert simulate((95, 100, 94)).orders[0].reason == "invalid_stop"
    assert simulate().orders[0].status == "expired"
    assert simulate((100, 101, 94), max_amount=D(5)).trades[0].net_pnl == -5
    with pytest.raises(ValueError):
        simulate(fraction=D(".01"), limit=D(".005"))
    with pytest.raises(ValueError):
        simulate(bars=0)
