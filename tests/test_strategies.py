from decimal import Decimal as D

import pytest

from quant_backtest.data import load_market
from quant_backtest.engine import run_backtest
from quant_backtest.strategies import EMACrossover


def test_ema_crosses_after_warmup_and_executes_both_directions(write_market):
    values = [3, 2, 1, 4, 5, 0.5, 0.5]
    market = load_market(write_market([
        f"2024-01-01T{hour:02d}:00:00Z,{price},{price},{price},{price},1"
        for hour, price in enumerate(values)
    ]), "ETH/USDT", "1h")
    result = run_backtest(market, EMACrossover(fast=2, slow=3), initial_cash=D(10), order_notional=D(5))
    buy, sell = result.orders
    assert (buy.signal_bar.hour, buy.executed_at.hour, buy.fill.price) == (3, 4, D(5))
    assert (sell.signal_bar.hour, sell.executed_at.hour, sell.fill.price) == (5, 6, D("0.5"))
    assert result.trades[0].net_pnl == D("-4.5")


@pytest.mark.parametrize(("fast", "slow"), [(0, 5), (5, 5), (10, 5), (True, 5), (2.5, 5)])
def test_ema_rejects_invalid_windows(fast, slow):
    with pytest.raises(ValueError, match="EMA"):
        EMACrossover(fast=fast, slow=slow)
