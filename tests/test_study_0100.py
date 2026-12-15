from datetime import UTC, datetime
from decimal import Decimal as D

import pytest

from research import study_0100 as study
from research.um import H

T = datetime(2024, 1, 10, tzinfo=UTC)


def test_cutoffs_inclusive():
    assert [study.tail(D(x)) for x in (".00030", ".000299", "-.0001", "-.000099")] == [
        "positive", "", "negative", ""]


def test_regime_never_reads_today():
    closes = {T-i*H: D(200-i) for i in range(1, 170)}
    before = study.state(T+16*H, closes)
    assert before[0] == "up" and before[1] > 0
    closes[T] = D("0.1")
    assert before == study.state(T+16*H, closes)


def test_control_previous_month_hour_and_no_reuse():
    candidates = {T-48*H: 1, T-72*H: 1, T-24*H: 1, T-56*H: 1, T+48*H: 1,
                  T-120*H: 2, T-240*H: 1}
    assert study.control(T, 1, candidates, []) == T-48*H
    assert study.control(T, 1, candidates, [T-48*H]) is None


def test_future_funding_not_part_of_event_decision():
    closes = {T-i*H: D(200-i) for i in range(1, 170)}
    rates = {T: (T, D(".0003"), None), T+8*H: (T+8*H, D("0"), None)}
    point = study.calendar(closes, rates)[0]
    rates[T+8*H] = (T+8*H, D("-.01"), D("500"))
    assert point == study.calendar(closes, rates)[0]
    assert point["status"] == "unmatched" and point["signal"] == T+H/2


def test_power_guard_and_month_weighting():
    assert study.inference([1, 2], [0, 0]) == {}
    stats = study.inference([10, 10, -5], [0, 0, 1])
    assert stats["lower"] == pytest.approx(-5)
    assert stats["upper"] == pytest.approx(10)
    assert stats == study.inference([10, 10, -5], [0, 0, 1])


def test_only_interior_funding_settles():
    from quant_backtest.data import Candle
    bars = {T+i*H: Candle(T+i*H, *([D(100)]*5)) for i in range(26)}
    paid = {T+i*H: (T+i*H, D(".001"), D("110")) for i in (0, 8, 16, 24)}
    rows, flows, marks = study.simulate(T, 1, bars, bars, paid)
    assert [r["funding"] for r in rows] == [0, D("-2.75"), D("-8.25")]
    assert len(flows) == 3 and len(marks) == 24
    assert rows[1]["net"] == D("-6.25")
    paid[T+8*H] = (T+8*H, D(".001"), None)
    assert study.simulate(T, 1, bars, bars, paid) is None

def test_insufficient_years_and_negative_paired_net_block_promotion():
    row = dict(pairs=30, months=12, power=.86, lower=1, paired_net=3)
    assert study.passes(row, [1, 2])
    assert not study.passes(row, [1, None])
    assert not study.passes(row | {"paired_net": -1}, [1, 2])
    assert not study.passes(dict(pairs=0, months=0), [None, None])


def test_spacing_is_applied_before_matching():
    closes = {T+i*H: D(200+i) for i in range(-169, 26)}
    rates = {T+i*H: (T+i*H, D(".0004"), None) for i in (0, 8, 16, 24, 32)}
    assert [p["status"] for p in study.calendar(closes, rates)] == [
        "unmatched", "overlap", "overlap", "overlap", "unmatched"]

def test_replica_requires_distinct_directories_and_identical_bytes(tmp_path):
    from research.verify_0100 import compare
    first, second = tmp_path/"a", tmp_path/"b"
    for folder in (first, second):
        folder.mkdir()
        (folder/"data").write_bytes(b"abc")
    with pytest.raises(ValueError):
        compare(first, first)
    compare(first, second)
    (second/"data").write_bytes(b"ABC")
    with pytest.raises(ValueError):
        compare(first, second)

def test_reject_tampered_inference():
    from research.verify_0100 import verify_stats
    stats = {k: str(v) for k,v in study.inference([10., -5.], [0,1]).items()}
    verify_stats(stats, [10., -5.], [0,1])
    with pytest.raises(ValueError):
        verify_stats(stats | {"power":"1"}, [10., -5.], [0,1])
