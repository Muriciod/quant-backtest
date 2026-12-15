import numpy as np
import pytest

from quant_backtest.calibration import processes, calibrate, family


def test_synthetic_properties_and_known_shifts():
    x = processes(np.random.default_rng(5), 50000)
    assert np.allclose(x.mean(0), [0,.001,0,.001,0,0], atol=.00065)
    assert np.allclose(x[:, 1]-x[:, 0], .001)
    assert np.allclose(x[:, 3]-x[:, 2], .001)
    assert np.corrcoef(x[1:,2], x[:-1,2])[0,1] == pytest.approx(.6, abs=.02)
    assert x[25000:,4].std()/x[:25000,4].std() == pytest.approx(3, abs=.12)
    assert np.corrcoef(x[1:,5], x[:-1,5])[0,1] > .12


def test_family_null_and_duplicates():
    known = np.array([[0., .1], [.2, .1], [.1, .2]])
    p = family(known, np.array([.2, .1]))
    assert p == .75
    assert family(np.tile(known, 2), np.tile([.2, .1], 2)) == p


def test_calibration_repeatable():
    a, b = calibrate(reps=5, draws=49)
    c, d = calibrate(reps=5, draws=49)
    assert a == c and b == d
    assert len(a)==18 and len(b)==6
    assert all(0 <= r["coverage"] <= 1 for r in a)
    assert all(r["sharpe_coverage"] == r["coverage"] for r in a if r["target"] == 0)
    with pytest.raises(ValueError):
        calibrate(reps=0)
    assert all(r["holm_fwer"] <= r["unadjusted_fwer"] for r in b)
