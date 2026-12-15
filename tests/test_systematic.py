from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal as D
from xml.etree import ElementTree

import pytest

from quant_backtest.context import Frame, Levels, VWAP, frames
from quant_backtest.data import Candle, MarketData
from quant_backtest.engine import run_backtest
from quant_backtest.sizing import Protection
from quant_backtest.strategies import Signal

START = datetime(2024, 1, 1, tzinfo=UTC)
STEP = timedelta(minutes=15)
BAR = Candle(START, D(100), D(102), D(95), D(100), D(1))
VW = VWAP("traded", D(99), reclaim=True)
POINT = Frame(None, None, 1, Levels(event="choch_up"), VW, VW)


@pytest.mark.parametrize("name", ["A", "B", "C"])
def test_independent_and_time_cap(name):
    from quant_backtest.setups import decision
    active = Levels(low=D(96))
    point = POINT if name != "B" else replace(POINT, trend=-1, daily=replace(VW, reclaim=False))
    assert decision(name, BAR, point, active) == Protection(D(95), D(2), 16)
    neutral = replace(POINT, structure=Levels(), trend=0)
    assert decision(name, BAR, neutral, Levels()) == Signal.HOLD
    late = replace(BAR, timestamp=START+93*STEP)
    assert decision(name, late, point, active).bars == 1
    assert decision(name, replace(BAR, timestamp=START+94*STEP), point, active) == Signal.HOLD
    assert decision(name, replace(BAR, timestamp=START+95*STEP), point, active) == Signal.HOLD


def test_report_reconciliation_and_chart(tmp_path):
    from research.study_070 import summarize, chart

    class Fixture:
        def on_close(self, candle, account):
            if candle.timestamp in (START, START+STEP*2):
                return Protection(D(95), D(2), 16)
            return Signal.HOLD

    bars = [replace(BAR, timestamp=START+i*STEP) for i in range(96)]
    bars[1] = replace(bars[1], high=D(111), low=D(98))
    bars[3] = replace(bars[3], high=D(111))
    market = MarketData("X", STEP, tuple(bars), "")
    result = run_backtest(market, Fixture(), initial_cash=D(10000))
    stats, days = summarize(result)
    assert stats["expectancy_r"] == .5 and stats["realized_rr"] == 2
    assert stats["max_daily_loss"] == 0 and days[0]["end"] == D("10024.875")
    assert stats["max_drawdown"] == .0025 and stats["ambiguous"] == 1
    assert stats["max_risk"] == .0025 and stats["mean_minutes_upper"] == 15
    for name in ("a", "b"):
        chart(tmp_path / name, "X", market, list(frames(market)), result.trades[1])
    assert (tmp_path/"a").read_bytes() == (tmp_path/"b").read_bytes()
    assert "ambigua" in "".join(ElementTree.parse(tmp_path/"a").getroot().itertext())
    assert "2024-01-01 00:45" in (tmp_path/"a").read_text(encoding="utf-8")


def test_full_reproduction(tmp_path):
    from research.study_070 import evaluate
    bars = [replace(BAR, timestamp=START+i*STEP) for i in range(96)]
    bars[31] = replace(bars[31], close=D(102))
    bars[32] = replace(bars[32], close=D(96))
    bars[33] = replace(bars[33], close=D(102))
    market = MarketData("X", STEP, tuple(bars), "")
    for folder in ("a", "b"):
        path = tmp_path/folder
        path.mkdir()
        evaluate(market, path)
    a, b = tmp_path/"a", tmp_path/"b"
    assert list(a.glob("*.svg"))
    assert {f.name:f.read_bytes() for f in a.iterdir()} == {f.name:f.read_bytes() for f in b.iterdir()}
