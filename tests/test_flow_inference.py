import numpy as np
import pytest

from quant_backtest.flow_inference import intervals, calibrate, decision


def test_annual_cluster_inference():
    data = np.column_stack([np.arange(-3, 4), np.arange(7)])
    mean, low, high = intervals(data)
    np.testing.assert_allclose(mean, [0, 3])
    np.testing.assert_allclose(high - mean, 3.143 / np.sqrt(1.5))
    np.testing.assert_allclose(mean - low, high - mean)
    with pytest.raises(ValueError):
        intervals(data[1:])


def test_calibration_repeats_and_records_failures():
    frames = calibrate(80)
    assert frames == calibrate(80)
    assert len(frames) == 5
    assert all(0 <= r["power"] <= 1 for r in frames)
    assert not frames[-1]["passed"]


def test_admission_requires_power_and_minimums():
    args = dict(mean=np.array([11, 11]), lower=np.array([1,2]), upper=np.array([21,20]),
                assets_positive=True, stress=1, sample_ok=True, calibrated=True)
    assert decision(**args) == "favorable"
    for condition in ("sample_ok", "calibrated", "assets_positive"):
        assert decision(**(args | {condition:False})) == "insufficient"
    assert decision(**(args | dict(upper=np.array([5, 21]),mean=np.array([3,11])))) == "negative"


def test_absent_year_blocks_inference_even_with_favorable_outcomes():
    import pandas as pd
    from research.study_050 import analyze
    rows = pd.DataFrame([dict(status="matched",year=y,symbol="BTC/USDT",trend="bull",volatility="low",
                              base_bp=30,excess_bp=15,stress_bp=2,control_base_bp=15,gross_bp=62,lag_hours=10)
                         for y in range(2018,2025) if y != 2021])
    result, _ = analyze(rows, True)
    assert result["missing_years"] == [2021]
    assert not result["annual_inference_available"]
    assert result["decision"] == "insufficient"
