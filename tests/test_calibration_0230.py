import numpy as np
import pytest

from quant_backtest.bootstrap import block_starts, resample
from research import calibrate_0230 as cal


def test_paired_blocks_match_engine_even_with_truncation():
    data = np.random.default_rng(12).normal(0, .01, (33, 2))
    starts = block_starts(33, 7, 99, 23)
    actual = cal.block_means(data, starts)
    expected, _ = resample(data, np.zeros_like(data), starts, 7)
    np.testing.assert_allclose(actual, expected["mean"], atol=1e-15)


def test_joint_requires_both_and_wilson_covers_boundary():
    lo = np.array([[-12., -5.], [2., -4.], [1., 1.], [-30., 2.]])
    row = cal.metrics(lo, lo+20, 11.)
    assert row["both_zero"] == .25 and row["any_zero"] == .75
    assert row["power10"] == .50 and row["power20"] == .75
    assert row["mde80"] == 30
    assert row["cover_net"] == .25
    assert cal.wilson(0., 2000)[1] == pytest.approx(.0019171, abs=.000001)


def test_balanced_planners_agree_on_effective_count():
    plan = cal.planners()
    assert plan["cml"]["effective"] == pytest.approx(364/1.22)
    assert plan["oi"]["effective_excess"] == pytest.approx(364/1.22)
    assert plan["oi"]["mde_bp"] == pytest.approx(plan["cml"]["mde_bp"])


def test_synthetic_factor_and_unit_variance():
    x = cal.panel(np.random.default_rng(123), "cross", 80)
    assert x.shape == (80, 364, 4, 2)
    assert np.std(x) == pytest.approx(120/np.sqrt(2), rel=.015)
    assert np.corrcoef(x[:, :, 0, 0].ravel(), x[:, :, 1, 0].ravel())[0, 1] == pytest.approx(.6, abs=.02)
    assert np.array_equal(cal.panel(np.random.default_rng(123), "cross", 80), x)
