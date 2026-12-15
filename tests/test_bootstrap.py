from datetime import date
import numpy as np
import pytest

from quant_backtest.bootstrap import (block_starts, check_window, effective_size, holm,
                                      resample, tail_p)


@pytest.mark.parametrize("length", [2, 3, 4])
def test_blocks_match_explicit_paths_and_preserve_pairing(length):
    r = np.array([-.1, .2, -.4, .2, .3, -.1, .04, -.15])
    data = np.column_stack([r, -r, r])
    control = np.column_stack([r, r, -r])
    starts = block_starts(len(r), length, 60, 42)
    np.testing.assert_array_equal(starts, block_starts(len(r), length, 60, 42))
    assert starts.min() == 0 and starts.max() == len(r) - length
    indices = (starts[:, :, None] + np.arange(length)).reshape(len(starts), -1)[:, :len(r)]
    paths = data[indices]
    wealth = np.concatenate([np.ones((60, 1, 3)), np.cumprod(1 + paths, axis=1)], axis=1)
    draws, center = resample(data, control, starts, length)
    np.testing.assert_allclose(draws["drawdown"], (1 - wealth / np.maximum.accumulate(wealth, axis=1)).max(axis=1), atol=1e-14)
    np.testing.assert_allclose(draws["mean"], paths.mean(axis=1), atol=1e-14)
    np.testing.assert_allclose(draws["sharpe"], paths.mean(axis=1) / paths.std(axis=1, ddof=1) * np.sqrt(365), atol=1e-14)
    np.testing.assert_allclose(draws["excess"], (paths - control[indices]).mean(axis=1), atol=1e-14)
    possible = np.arange(len(r)-length+1)
    all_paths = possible[:, None] + np.arange(len(r)) % length
    np.testing.assert_allclose(center, (data-control)[all_paths].mean(axis=(0, 1)), atol=1e-14)


def test_constants_and_ties():
    x = np.full((10, 2), .02)
    d, center = resample(x, x, block_starts(10, 3, 20, 4003), 3)
    assert np.isnan(d["sharpe"]).all()
    assert not d["drawdown"].any()
    assert not center.any()
    assert tail_p(np.zeros(10), 0) == 1
    assert tail_p(np.zeros(10), .01) == pytest.approx(1/11)
    assert np.isnan(effective_size(x, 3)).all()


def test_persistence_reduces_effective_size_and_holm_keeps_order():
    x = np.repeat([-1., 1.], 10)[:, None]
    assert effective_size(x, 2)[0] == pytest.approx(20 / (1 + 17 / 20))
    np.testing.assert_allclose(holm([.04, .2, .01, .05]), [.12, .2, .04, .12])


def test_invalid_blocks_and_reserved_dates():
    for length in (0, 10, 11):
        with pytest.raises(ValueError):
            block_starts(10, length, 4, 1)
    for end in ("2025-01-02", "2024-12-31"):
        with pytest.raises(ValueError):
            check_window("2024-12-30", end, 2)
    assert check_window("2024-12-30", "2025-01-01", 2) == date(2024, 12, 30).toordinal()
    with pytest.raises(ValueError):
        resample(np.array([[-1.], [.1], [.2]]), np.ones((3, 1)), np.array([[0, 1]]), 2)
