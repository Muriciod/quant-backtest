from dataclasses import replace
from decimal import Decimal as D

import pytest

from quant_backtest.data import load_market
from quant_backtest.engine import run_backtest
from quant_backtest.execution import ExecutionCosts
from quant_backtest.strategies import BuyAndHold, Signal


ROWS = [
    "2024-01-01T00:00:00Z,20,25,19,22,5",
    "2024-01-02T00:00:00Z,100,105,80,90,6",
    "2024-01-03T00:00:00Z,120,125,1,1,7",
]


class RoundTrip:
    def on_close(self, candle, account):
        return Signal.EXIT if account.quantity else Signal.ENTER


def simulate(write_market, rows=ROWS, strategy=None, notional="510", cash="1000"):
    market = load_market(write_market(rows), "BTC/USDT", "1d")
    return run_backtest(
        market, strategy if strategy is not None else RoundTrip(),
        initial_cash=D(cash), order_notional=D(notional),
        costs=ExecutionCosts(entry_fee_bps=D(100), exit_fee_bps=D(200), slippage_bps=D(200)),
    )


def test_round_trip_fills_on_next_opens_and_reconciles_costs(write_market):
    result = simulate(write_market)
    buy, sell, expired = result.orders
    assert (buy.status, sell.status, expired.status) == ("filled", "filled", "expired")
    assert buy.signal_bar.date().isoformat() == "2024-01-01"
    assert buy.executed_at.date().isoformat() == "2024-01-02"
    assert sell.executed_at.date().isoformat() == "2024-01-03"
    assert (buy.fill.price, sell.fill.price, buy.fill.quantity) == (D("102"), D("117.6"), D(5))
    assert (buy.fill.fee, sell.fill.fee) == (D("5.10"), D("11.76"))
    assert (buy.fill.slippage, sell.fill.slippage) == (D(10), D(12))
    trade, = result.trades
    assert (trade.gross_pnl, trade.net_pnl) == (D(100), D("61.14"))
    assert [point.equity for point in result.equity] == list(map(D, ["1000", "1000", "934.90", "1061.14"]))
    assert result.equity[-1].cash == D("1061.14")
    assert result.equity[-1].realized_pnl == D("61.14")
    assert result.equity[-1].quantity == 0


def test_open_long_at_end_is_marked_to_market(write_market):
    result = simulate(write_market, ROWS[:2], BuyAndHold())
    mark = result.equity[-1]
    assert (mark.cash, mark.quantity, mark.equity) == (D("484.90"), D(5), D("934.90"))
    assert (mark.realized_pnl, mark.unrealized_pnl) == (D(0), D("-65.10"))
    assert result.trades == ()
    assert [order.status for order in result.orders] == ["filled"]


def test_rejects_order_when_fee_pushes_cost_over_cash(write_market):
    result = simulate(write_market, ROWS[:2], BuyAndHold(), notional="1000")
    rejected, = result.orders
    assert (rejected.status, rejected.reason, rejected.fill) == ("rejected", "insufficient_cash", None)
    assert result.equity[-1].equity == D(1000)
    assert result.equity[-1].quantity == 0


def test_accepts_entry_with_exactly_enough_cash(write_market):
    result = simulate(write_market, ROWS[:2], BuyAndHold(), notional="990", cash="999.90")
    assert result.orders[0].status == "filled"
    assert result.equity[-1].cash == 0


def test_final_signal_expires_without_a_fill(write_market):
    result = simulate(write_market, ROWS[:1], BuyAndHold())
    expired, = result.orders
    assert (expired.status, expired.reason, expired.executed_at) == ("expired", "end_of_data", None)
    assert result.equity[-1].equity == D(1000)


def test_changing_future_prices_cannot_change_past_events(write_market):
    original = simulate(write_market)
    changed = simulate(write_market, ROWS[:2] + ["2024-01-03T00:00:00Z,900,950,650,700,7"])
    assert original.orders[0] == changed.orders[0]
    assert original.equity[:3] == changed.equity[:3]
    assert original.orders[1].fill.price != changed.orders[1].fill.price


def test_engine_rejects_out_of_order_programmatic_market(write_market):
    market = load_market(write_market(ROWS), "BTC/USDT", "1d")
    shuffled = replace(market, candles=tuple(reversed(market.candles)))
    with pytest.raises(ValueError, match="cronológico"):
        run_backtest(shuffled, BuyAndHold(), initial_cash=D(1000), order_notional=D(100))


@pytest.mark.parametrize(("signal", "reason"), [(Signal.ENTER, "position_already_open"), (Signal.EXIT, "no_position")])
def test_invalid_position_transitions_are_audited(write_market, signal, reason):
    class ConstantSignal:
        def on_close(self, candle, account):
            return signal

    result = simulate(write_market, strategy=ConstantSignal())
    assert (result.orders[1].status, result.orders[1].reason) == ("rejected", reason)
