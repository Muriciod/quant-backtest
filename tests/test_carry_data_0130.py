from datetime import timedelta
import pytest
from research import carry_data_0130 as data
from research.um import START, END, H


def test_bounded_queries_use_no_holdout_or_public_keys():
    for name,url in data.requests():
        assert "2025-" not in url
        if "endTime=" in url:
            assert int(url.split("endTime=")[1].split("&")[0]) < 1735689600000
    assert data.protocol()


def test_spot_clock_only_tolerates_the_confirmed_halt():
    t = START+timedelta(days=82,hours=12)
    assert data.halt(t) and data.halt(t+H)
    assert not data.halt(t-H) and not data.halt(t+2*H)
    assert not data.halt(END)


def test_incomplete_or_duplicate_hourly_grid_is_rejected():
    for times in ([START], [START,START], [END], [START,START+H*2]):
        with pytest.raises(ValueError):
            data.grid(times)
