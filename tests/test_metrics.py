from decimal import Decimal as D
from math import sqrt

import pytest

from quant_backtest.data import load_market
from quant_backtest.engine import run_backtest
from quant_backtest.metrics import calculate_metrics
from quant_backtest.strategies import BuyAndHold, Signal


def prices(values):
    return [
        f"2024-01-{day:02d}T00:00:00Z,{open_},{max(open_, close)},{min(open_, close)},{close},1"
        for day, (open_, close) in enumerate(values, start=1)
    ]


def evaluate(write_market, values, strategy):
    market = load_market(write_market(prices(values)), "ETH/USDT", "1d")
    return calculate_metrics(run_backtest(market, strategy, initial_cash=D(1000), order_notional=D(100)))


def test_drawdown_and_sortino_use_close_returns_and_all_periods(write_market):
    metrics, drawdown = evaluate(write_market, [(100, 100), (100, 200), (90, 90), (90, 90)], BuyAndHold())
    assert list(drawdown) == pytest.approx([0, 0, 0, 0.1, 0.1])
    assert metrics["max_drawdown"] == pytest.approx(0.1)
    assert metrics["capital_final"] == 990
    assert metrics["net_return"] == pytest.approx(-0.01)
    assert metrics["sortino"] == pytest.approx(0, abs=1e-12)
    assert metrics["sharpe"] == pytest.approx(0, abs=1e-12)
    assert metrics["calmar"] == pytest.approx((0.99 ** (365 / 4) - 1) / 0.1)
    assert metrics["market_exposure"] == 0.75


def test_annualization_and_sample_sharpe(write_market):
    metrics, _ = evaluate(write_market, [(100, 100), (100, 200), (200, 310)], BuyAndHold())
    # Period returns are 0, 10%, 10%, so the sample s.d. is 0.1 / sqrt(3).
    assert metrics["sharpe"] == pytest.approx((2 / 3) * sqrt(3 * 365))
    assert metrics["sortino"] is None
    assert metrics["calmar"] is None


def test_sortino_rms_includes_positive_and_flat_periods(write_market):
    metrics, _ = evaluate(write_market, [(100, 100), (100, 200), (180, 180)], BuyAndHold())
    # Returns are 0, 1/10 and -1/55. The downside RMS is 1/(55 sqrt(3)).
    assert metrics["sortino"] == pytest.approx(1.5 * sqrt(3 * 365))


def test_closed_trade_statistics_and_streaks(write_market):
    class Alternate:
        def on_close(self, candle, account):
            return Signal.EXIT if account.quantity else Signal.ENTER

    metrics, _ = evaluate(write_market, [
        (100, 100), (100, 100), (120, 120), (100, 100), (110, 110), (100, 100), (90, 90),
    ], Alternate())
    assert metrics["total_trades"] == 3
    assert metrics["win_rate"] == pytest.approx(2 / 3)
    assert metrics["profit_factor"] == 3
    assert metrics["expectancy"] == pytest.approx(20 / 3)
    assert metrics["average_win"] == 15
    assert metrics["average_loss"] == -10
    assert metrics["longest_win_streak"] == 2
    assert metrics["longest_loss_streak"] == 1
    assert metrics["gross_pnl"] == metrics["net_pnl"] == 20


def test_undefined_ratios_on_single_bar_and_no_closed_trades(write_market):
    metrics, _ = evaluate(write_market, [(100, 100)], BuyAndHold())
    for key in ("sharpe", "sortino", "calmar", "profit_factor", "expectancy", "win_rate", "average_win", "average_loss"):
        assert metrics[key] is None
    assert metrics["market_exposure"] == metrics["net_pnl"] == metrics["max_drawdown"] == 0
