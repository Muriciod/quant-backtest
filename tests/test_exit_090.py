from datetime import UTC, datetime, timedelta
from decimal import Decimal as D

from quant_backtest.data import Candle, MarketData
from quant_backtest.engine import run_backtest
from quant_backtest.execution import ExecutionCosts
from quant_backtest.sizing import Protection
from quant_backtest.strategies import Signal

START = datetime(2024, 1, 1, tzinfo=UTC)
STEP = timedelta(minutes=15)


def run(rows, manager, costs=ExecutionCosts()):
    candles = tuple(Candle(START+i*STEP,D(o),D(h),D(l),D(c),D(1))
                    for i,(o,h,l,c) in enumerate(((100,101,99,100),*rows)))
    class Enter:
        def on_close(self, bar, account):
            return Protection(D(95),D(2),5) if bar.timestamp == START else Signal.HOLD
    return run_backtest(MarketData("X",STEP,candles,""),Enter(),initial_cash=D(10000),
                        costs=costs, manage_exit=manager)


def test_profit_protection_activates_at_next_open_and_preserves_r():
    from quant_backtest.exit_management import protect_profit
    result = run([(100,106,98,105),(106,109,104,108),(107,109,103,104)],protect_profit)
    t, = result.trades
    assert t.entry.risk == 25 and t.entry.protection.stop == 95
    assert t.exit.reason == "profit_stop" and t.exit.fill.price == D("104.25")
    assert t.net_pnl == D("21.25") and result.equity[-1].cash == D("10021.25")
    assert [m.stop for m in result.stop_updates] == [D("101.25"),D("104.25")]
    assert result.stop_updates[0].effective_at == START+2*STEP


def test_profit_ignores_high_and_fills_gap_at_open():
    from quant_backtest.exit_management import protect_profit
    r = run([(100,109,97,104),(103,106,99,105),(99,106,97,103)],protect_profit)
    t, = r.trades
    assert t.exit.reason == "profit_gap" and t.exit.fill.price == 99 and t.r_multiple == D("-.2")
    u, = r.stop_updates
    assert u.effective_at == START+3*STEP


def test_market_exit_next_open_and_stop_gap_priority():
    from quant_backtest.exit_management import ExitUpdate
    def close(bar, entry, costs):
        return ExitUpdate(close=True)
    for opening, reason in [(102,"structure_exit"),(90,"stop_gap")]:
        t, = run([(100,105,97,103),(opening,120,80,100)],close).trades
        assert t.exit.reason == reason and t.exit.fill.reference_price == opening
        assert t.exit.executed_at == START+2*STEP


def test_profit_stop_locks_net_r_with_costs():
    from quant_backtest.exit_management import protect_profit
    t, = run([(100,109,99,107),(106,108,100,101)],protect_profit,ExecutionCosts(10,12,5)).trades
    assert t.exit.reason == "profit_stop"
    est_close = (D(107)*D(".9995")*D(".9988")-D("100.05")*D("1.001")) / D("5.311493")
    assert abs(t.r_multiple-(est_close-D(".75"))) < D("1e-24")


def test_profit_updates_cannot_depend_on_later_range():
    from quant_backtest.exit_management import protect_profit
    prefix = [(100,108,98,106)]
    slow = run([*prefix,(106,108,105,107)],protect_profit)
    fast = run([*prefix,(106,112,95,100)],protect_profit)
    assert slow.stop_updates[0] == fast.stop_updates[0]
    assert fast.trades[0].exit.ambiguous and fast.trades[0].exit.reason == "profit_stop"
    assert fast.trades[0].exit.fill.reference_price == D("102.25")
