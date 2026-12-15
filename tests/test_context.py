from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal as D

import pytest

from quant_backtest.data import Candle, MarketData


def market(n=32, minutes=15, start=datetime(2024, 1, 1, tzinfo=UTC)):
    step = timedelta(minutes=minutes)
    return MarketData("X", step, tuple(
        Candle(start+i*step, D(10), D(15), D(7), D(11), D(1), D(10))
        for i in range(n)), "")


@pytest.mark.parametrize("minutes", [15, 5])
def test_only_closed_frames_and_prefix(minutes):
    from quant_backtest.context import frames
    n = 60//minutes
    data = market(8*n, minutes)
    points = list(frames(data))
    assert points[n-2].hour is None and points[n-1].hour.volume == n
    assert points[4*n-2].four is None and points[4*n-1].four.volume == 4*n
    assert points[4*n].four == points[4*n-1].four
    assert points[:5*n+1] == list(frames(replace(data, candles=data.candles[:5*n+1])))


def test_strict_confirmation_sweep_and_breaks():
    from quant_backtest.context import Structure
    s = Structure(width=1, interval=timedelta(minutes=15))
    def feed(h, l, close=10):
        return s.update(replace(next(bars), high=D(h), low=D(l), close=D(close)))

    bars = iter(market().candles)
    feed(11, 9)
    assert feed(13, 8).low is None
    p = feed(12, 9)
    assert (p.high, p.low) == (13, 8)
    assert feed(12, 7).sweep == "low"
    assert feed(12, 6, 7).event == "bos_down"
    assert feed(12, 7, 7).low_kind == "LL"
    assert feed(16, 9, 15).event == "choch_up"
    assert feed(15, 10, 14).high_kind == "HH"
    assert feed(17, 9, 16).event is None
    assert feed(18, 9, 17).event == "bos_up"


def test_quote_vwap_bands_crosses_and_resets():
    from quant_backtest.context import frames
    data = market(673)
    a, b, *rest = data.candles
    a = replace(a, close=D(9))
    b = replace(b, volume=D(3), quote_asset_volume=D(42), close=D(14))
    points = list(frames(replace(data, candles=(a, b, *rest))))
    day = points[1].daily
    assert day.value == 13 and day.cross == "up" and day.reclaim
    assert abs(day.upper - 13 - D(3).sqrt()) < D("1e-24")
    assert abs(day.deviation_pct - D(100)/13) < D("1e-24")
    assert points[2].daily.cross == "down"
    assert points[96].daily.value == 10 and points[96].daily.cross is None
    assert points[96].weekly.value > 10 and points[672].weekly.value == 10


def test_typical_zero_and_reserve():
    from quant_backtest.context import frames
    data = market(2)
    a, b = data.candles
    out = list(frames(replace(data, candles=(replace(a, volume=D(0), quote_asset_volume=None),
                                            replace(b, quote_asset_volume=None)))))
    assert out[0].daily.value is None
    assert out[1].daily.source == "typical" and out[1].daily.value == 11
    with pytest.raises(ValueError):
        list(frames(market(start=datetime(2025, 1, 1, tzinfo=UTC))))
    with pytest.raises(ValueError):
        list(frames(replace(data, candles=(a, a))))


def test_standalone_structure_rejects_reserved_or_unordered_hours():
    from quant_backtest.context import Structure
    state = Structure()
    with pytest.raises(ValueError):
        state.update(market(start=datetime(2025, 1, 1, tzinfo=UTC)).candles[0])
    bar = market().candles[0]
    state.update(bar)
    with pytest.raises(ValueError):
        state.update(bar)


def test_never_use_partial_hour_or_early_pivot():
    from quant_backtest.context import frames
    data = market(12)
    bars = list(data.candles)
    bars[6] = replace(bars[6], high=D(18), low=D(5))
    out = list(frames(replace(data, candles=tuple(bars)), width=1))
    assert out[6].hour.high == 15 and out[7].hour.high == 18
    assert all(p.structure.high is None for p in out[:11])
    assert out[11].structure.high == 18 and out[11].structure.low == 5
