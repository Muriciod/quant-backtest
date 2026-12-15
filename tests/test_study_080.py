from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal as D

import pytest

from quant_backtest.data import Candle, MarketData
from quant_backtest.engine import run_backtest
from quant_backtest.execution import ExecutionCosts
from quant_backtest.sizing import Protection
from quant_backtest.strategies import Signal

START = datetime(2024, 1, 1, tzinfo=UTC)
STEP = timedelta(minutes=15)
BAR = Candle(START, D(100), D(101), D(99), D(100), D(1), D(100))


def fixture():
    class Single:
        def on_close(self, bar, account):
            if bar.timestamp == START:
                return Protection(D("99.9"), D(2), 16)
            return Signal.HOLD
    bars = [replace(BAR, timestamp=START+i*STEP) for i in range(96)]
    bars[0] = replace(BAR, close=D("99.5"))
    bars[1] = replace(bars[1], low=D(100))
    market = MarketData("X", STEP, tuple(bars), "")
    result = run_backtest(market, Single(), initial_cash=D(10000), costs=ExecutionCosts(10,12,5))
    return market, result


def test_audit_target_loss_and_tampering():
    from research.study_080 import diagnose
    market, result = fixture()
    t, = result.trades
    row = diagnose(market, result, t)
    assert row["tp_loss"] and row["stop_bp"] == 10 and row["target_bp"] == 20
    assert row["entry_slip_bp"] == 5
    assert row["signal_gap_bp"] == pytest.approx(D(5000)/D("99.5"))
    assert row["loss_r"] < 1 and row["actual_cost_r"] > row["gross_r"]
    with pytest.raises(ValueError):
        diagnose(market, result, replace(t, net_pnl=D(100)))


def test_group_distribution_and_empty_period(tmp_path):
    from research.study_080 import describe, periods
    market, result = fixture()
    assert len(periods(result)) == 1
    data = describe([dict(scenario="base", setup="A", symbol="X", stop_bp=10, minutes_upper=15,
                          actual_cost_r=.4, tp_loss=1)])
    assert {"strategy","stop_bp","minutes_upper"} <= set(data.axis)
    assert data.p50.eq(.4).all() and data.tp_losses.eq(1).all()


def test_structural_stop_and_control_keep_same_levels():
    from quant_backtest.context import Frame, Levels, VWAP
    from quant_backtest.setups import decision
    vwap = VWAP("traded", D(100), reclaim=True)
    levels = Levels(direction=1, low=D(96))
    p = Frame(None, None, 1, levels, vwap, vwap)
    plan = decision("D", BAR, p, Levels())
    assert (plan.stop, plan.bars, plan.max_cost_r, plan.min_net_rr) == (96,32,D(".25"),D("1.25"))
    assert decision("D0", BAR, p, Levels()) == Protection(D(96), D(2), 32)
    for bad in (replace(p,trend=0), replace(p,structure=replace(levels,direction=-1)),
                replace(p,structure=replace(levels,low=BAR.low)), replace(p,daily=replace(vwap,reclaim=False))):
        assert decision("D", BAR, bad, Levels()) == Signal.HOLD
    assert decision("D", replace(BAR,volume=D(0)), p, Levels()) == Signal.HOLD
    assert decision("D", replace(BAR,timestamp=START+93*STEP), p, Levels()).bars == 1


def test_economic_study_reproducible_with_empty_periods():
    from research.study_080 import analyze
    bars = tuple(replace(BAR, timestamp=START+i*STEP) for i in range(96))
    market = MarketData("X", STEP, bars, "")
    first = analyze(market, ["D","D0"])
    assert first == analyze(market, ["D","D0"])
    assert len(first[2]) == 6 and all(x["gross_r"] is None for x in first[2])
    assert all(x["net_ex_top3"] == 0 for x in first[1])


def test_period_pnl_is_local_even_when_equity_carries_over():
    from research.study_080 import periods
    class First:
        def on_close(self, bar, account):
            return Protection(D(99), D(2), 8) if bar.timestamp == start else Signal.HOLD
    start = datetime(2024, 6, 30, tzinfo=UTC)
    bars = tuple(replace(BAR, timestamp=start+i*STEP) for i in range(192))
    result = run_backtest(MarketData("X", STEP,bars,""), First(), initial_cash=D(10000))
    first, second = periods(result)
    assert first["realized_pnl"] == -25 and second["capital_initial"] == 9975
    assert second["realized_pnl"] == second["net_pnl"] == 0


def test_independent_control_rejects_mismatched_excursion():
    import pandas as pd
    from types import SimpleNamespace
    from research.verify_080 import check_path
    bars = pd.DataFrame(dict(open=[100,102], high=[108,115], low=[98,94]))
    t = SimpleNamespace(opening=100, exit_ref=95, quantity=5, risk=25, mfe_r=1.6, mae_r=1,
                        mfe_minutes_upper=15, mae_minutes_upper=30, censored=True)
    check_path(t,bars,0,1)
    t.mfe_r = 3
    with pytest.raises(AssertionError):
        check_path(t,bars,0,1)


def test_cost_plot_orders_numeric_buckets_and_displays_tp_losses():
    from research.study_080 import describe
    from research.costs_080 import section
    data = describe([dict(scenario="base",setup="A",symbol="BTC",stop_bp=stop,
                          minutes_upper=30,actual_cost_r=cost,tp_loss=int(stop<25))
                     for stop,cost in [(150,.18),(32,.48),(12,.68)]])
    chart = section(data,"stop_bp","base")
    assert chart.index("10–25") < chart.index("25–50") < chart.index("100–200")
    assert "0,680" in chart and "1" in chart and "0,180" in chart
