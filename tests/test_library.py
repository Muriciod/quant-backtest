from datetime import UTC, datetime, timedelta
from decimal import Decimal as D

import pytest

from quant_backtest.data import Candle, MarketData
from quant_backtest.engine import run_backtest
from quant_backtest.strategies import strategy_spec, create_strategy


def market(prices, start=datetime(2024, 1, 1, tzinfo=UTC)):
    hours = timedelta(hours=1)
    candles = tuple(Candle(start + i * hours, *(D(p) for _ in range(4)), D(1)) for i, p in enumerate(prices))
    return MarketData("BTC/USDT", hours, candles, "synthetic")


CASES = [
    ("ema_crossover", {"fast": 2, "slow": 3}, [3, 2, 1, 4, 5, 1, 1], [4, 6]),
    ("donchian", {"entry": 3, "exit": 2}, [2, 3, 3, 4, 4, 2, 1], [4, 6]),
    ("bollinger", {"period": 3, "deviations": 1}, [5, 5, 2, 5, 5], [3, 4]),
    ("rsi", {"period": 2, "lower": 30, "upper": 50}, [5, 4, 3, 4, 4], [3, 4]),
    ("macd", {"fast": 2, "slow": 3, "signal": 2}, [4, 3, 2, 1, 5, 1, 1], [5, 6]),
    ("momentum", {"period": 2, "threshold": 0}, [1, 2, 3, 2, 2], [3, 4]),
]


@pytest.mark.parametrize("name,params,prices,expected", CASES)
def test_warmup_entry_exit_and_causal_prefix(name, params, prices, expected):
    def simulate(values):
        return run_backtest(market(values), create_strategy(name, params), initial_cash=100, order_notional=10)

    result = simulate(prices)
    assert [order.executed_at.hour for order in result.orders if order.fill] == expected
    assert len(result.trades) == 1
    assert result.equity[-1].quantity == 0
    changed = simulate(prices[:-1] + [1000, 2000])
    assert changed.equity[:len(prices)] == result.equity[:-1]
    assert changed.orders[0] == result.orders[0]
    assert changed.orders[1].signal_bar == result.orders[1].signal_bar


@pytest.mark.parametrize("name,params", [
    ("donchian", {"entry": 0}), ("bollinger", {"period": True}),
    ("rsi", {"lower": 70, "upper": 70}), ("macd", {"slow": 12}),
    ("momentum", {"period": -1}), ("bollinger", {"deviations": D("NaN")}),
    ("momentum", {"unexpected": 4}),
])
def test_invalid_parameters(name, params):
    with pytest.raises(ValueError):
        strategy_spec({"name": name, **params})


def test_flat_rsi_is_neutral():
    result = run_backtest(market([4] * 25), create_strategy("rsi", {}), initial_cash=100, order_notional=10)
    assert not result.orders


def test_donchian_uses_highs_not_closes():
    from dataclasses import replace
    data = market([1, 2, 3, 4])
    first = replace(data.candles[0], high=D(10))
    data = replace(data, candles=(first, *data.candles[1:]))
    result = run_backtest(data, create_strategy("donchian", {"entry": 2, "exit": 2}),
                          initial_cash=100, order_notional=10)
    assert [order.status for order in result.orders] == ["expired"]


def test_bollinger_uses_population_deviation():
    # El último cierre de [5, 5, 2] está a 1,414 sigmas poblacionales y 1,155 muestrales.
    result = run_backtest(market([5, 5, 2, 2]), create_strategy("bollinger", {"period": 3, "deviations": D("1.3")}),
                          initial_cash=100, order_notional=10)
    assert result.orders[0].executed_at.hour == 3


def test_rsi_wilder_preserves_older_losses():
    # Caídas de 2 y 2, luego subidas de 1 y 1. RSI de Wilder 33,33 y 60, aún inferior a 70.
    result = run_backtest(market([7, 5, 3, 4, 5, 6, 7]), create_strategy("rsi", {"period": 2, "upper": 70}),
                          initial_cash=100, order_notional=10)
    assert [order.executed_at.hour for order in result.orders] == [3, 6]


def test_reserved_candle_rejected_before_first_signal():
    class Probe:
        def on_close(self, candle, account):
            pytest.fail("se alcanzó la estrategia antes de validar la reserva")

    series = market([1, 2], datetime(2024, 12, 31, 23, tzinfo=UTC))
    with pytest.raises(ValueError, match="2025"):
        run_backtest(series, Probe(), initial_cash=100, order_notional=10)
    allowed = market([1], datetime(2024, 12, 31, 23, tzinfo=UTC))
    assert run_backtest(allowed, create_strategy("momentum", {}), initial_cash=100, order_notional=10).equity[-1].equity == 100
