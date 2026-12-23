import numpy as np
import pandas as pd
import pytest

from quant_terminal.discovery.lab import data
from research.preflight_0330 import decode


def test_bad_clocks_mixed_month_duplicate_and_invalid_ohlc():
    good = b"0,1,2,1,2,2,59999,3,4,1,1,0\n"
    assert decode(good, "klines", 0, 60000, 60000).iloc[0]["buy"] == 1
    for bad in [good+good, good.replace(b"59999", b"60000"), good.replace(b"0,1", b"60000,1"),
                good.replace(b"1,2,1", b"1,0,1"), good.replace(b"3,4", b"3,4.5"),
                good.replace(b"3,4", b"3,nan")]:
        with pytest.raises(ValueError):
            decode(bad, "klines", 0, 60000, 60000)
    for year in [2020, 2025, 2026]:
        with pytest.raises(ValueError):
            data.filename("BTC", year, 15)


def test_funding_requires_every_slot():
    good = b"1,8,-0.0001\n28800000,8,0.0002"
    assert decode(good, "fundingRate", 0, 57600000, 28800000).shape == (2, 2)
    with pytest.raises(ValueError):
        decode(good.splitlines()[0], "fundingRate", 0, 57600000, 28800000)


def test_missing_bar_is_not_aggregated_or_joined():
    frame, _ = data.synthetic("ETH", 15)
    broken = frame.drop(frame.index[2000])
    hourly = data.aggregate(broken, 15, 60)
    assert frame.index[2000] not in hourly.index
    parts = list(data.continuous({"ETH": broken, "BTC": frame}, 15))
    assert len(parts) == 2 and len(parts[0]["BTC"]) == 2000
    assert parts[1]["BTC"].index[0] == frame.index[2001]
    assert len(list(data.continuous({"BTC": frame}, 15))) == 1


def test_fictitious_prefix_and_payment_order():
    base, payments = data.synthetic("LINK", 60)
    full, all_payments = data.synthetic("LINK", 60, True)
    pd.testing.assert_frame_equal(base, full.iloc[:len(base)])
    assert np.array_equal(payments, all_payments[:len(payments)])
    assert np.all(np.diff(payments[:, 0]) == 8*60*60000)
    assert base.index[-1].month == 3 and full.index[-1].month == 4
