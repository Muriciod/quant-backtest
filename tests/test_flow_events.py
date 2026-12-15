from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal as D

import pytest

from quant_backtest.flow_events import select, outcome
from quant_backtest.order_flow import measure
from test_order_flow import candle


def synthetic(length, signals=(), controls=()):
    bars = [candle(i) for i in range(length)]
    neutral = replace(next(measure(bars)), relative_volume=D(1), imbalance=D(".3"))
    features = [neutral]*length
    for i in signals:
        features[i] = replace(neutral, imbalance=D("-.6"))
    for i in controls:
        features[i] = replace(neutral, imbalance=D(".2"))
    return bars, features, [("bull","low","other")]*((length+95)//96)


def test_matching_is_backward_unique_and_nonoverlapping():
    bars, features, labels = synthetic(40, [12,15,18,28,39], [1,4,9,14,33])
    rows = list(select(bars, features, labels))
    assert [(e.index,e.control,e.status) for e in rows] == [
        (12,4,"matched"), (15,None,"overlap"), (18,None,"unmatched"),
        (28,None,"unmatched"), (39,None,"censored")]
    assert list(select(bars[:26], features[:26], labels)) == rows[:3]


def test_strata_warmup_and_future_controls():
    bars, features, labels = synthetic(210, [12,108,204], [2,98,110,195])
    labels[0] = ("warmup",)*3
    labels[2] = ("bear","low","other")
    features[98] = replace(features[98],displacement=D("-.01"))
    features[195] = replace(features[195],relative_volume=D(".99"))
    assert [e.status for e in select(bars,features,labels)] == ["warmup","unmatched","unmatched"]


def test_execution_uses_only_next_opens_and_both_fees():
    bars = [candle(i) for i in range(8)]
    bars[6] = replace(bars[6],open=D(110))
    prices = outcome(bars, 1)
    assert prices["gross_bp"] == 1000
    assert prices["base_bp"] == pytest.approx(10000*(1.1*.9995*.9988/1.0005/1.001-1))
    bars[1] = replace(bars[1], close=D(120))
    bars[2] = replace(bars[2], high=D(200))
    assert outcome(bars,1)==prices
    with pytest.raises(ValueError):
        outcome(bars, 4)
    bars[6] = replace(bars[6],timestamp=datetime(2025,1,1,tzinfo=UTC))
    with pytest.raises(ValueError):
        outcome(bars,1)


def test_no_matching_over_year_boundary():
    bars, features, labels = synthetic(10, [4])
    bars = [replace(b,timestamp=datetime(2023,12,31,22,tzinfo=UTC)+(b.timestamp-bars[0].timestamp)) for b in bars]
    assert next(select(bars,features,labels)).status=="censored"


def test_expired_control_cannot_hide_unmatched_signal():
    t = 29*96
    rows = list(select(*synthetic(t+8, [t], [0])))
    assert len(rows) == 1 and rows[0].status == "unmatched"
    assert next(select(*synthetic(t+8, [t], [96]))).status == "matched"
