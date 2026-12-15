import numpy as np
import pandas as pd
import pytest

from research import leadlag_0210 as ll


def bars(n=24, start="2024-01-01"):
    t = pd.date_range(start, periods=n, freq="h", tz="UTC")
    x = pd.DataFrame(dict(open=100., close=101., high=102., low=99., volume=1e4,
                          quote=1e6, trades=50, rate=np.nan, payment_mark=np.nan),
                     index=t)
    x["paid_at"] = t.where(t.hour % 8 == 0)
    x.loc[x.paid_at.notna(), ["rate", "payment_mark"]] = [0.0001, 100.]
    return x


@pytest.mark.parametrize("fault", ["gap", "duplicate", "reserve", "payment", "mark", "volume", "price"])
def test_bad_panel(fault):
    x = bars()
    clock = x.index
    ll.validate(x, clock)
    if fault == "gap":
        x = x.iloc[1:]
    elif fault == "duplicate":
        x = pd.concat([x.iloc[:1], x])
    elif fault == "reserve":
        x = bars(start="2025-01-01")
        clock = x.index
    elif fault == "payment":
        x.loc[clock[0], "paid_at"] += pd.Timedelta(minutes=1)
    elif fault == "mark":
        x.loc[clock[0], "payment_mark"] = np.nan
    elif fault == "volume":
        x.loc[clock[2], "volume"] = 0
    else:
        x.loc[clock[2], "high"] = 100
    with pytest.raises(ValueError):
        ll.validate(x, clock)


def test_features_know_only_completed_hours():
    x = bars(72)
    x.loc[x.index[24], "close"] = 98.
    before = ll.features(x)
    cut = x.index[25]
    assert before.loc[cut, "move"] == pytest.approx(-200)
    assert before.loc[cut, "scale"] == pytest.approx(100)
    assert before.loc[cut, "previous"] == pytest.approx(100)
    assert before.loc[cut, "momentum"] == pytest.approx(-200)
    x.loc[cut:, "close"] = 110.
    pd.testing.assert_frame_equal(ll.features(x).loc[:cut], before.loc[:cut])


def test_liquidity_lag_and_exclusive_year_end():
    x = bars(24*24, "2023-12-10")
    x.loc["2023-12-30", "quote"] = 1.
    ok = ll.liquid(x)
    assert not ok.loc["2023-12-29"].any()
    assert ok.loc["2023-12-30"].all()
    assert not ok.loc["2023-12-31"].any()
    assert ok.loc["2024-01-01"].all()
    assert ll.calendar(x.index).sum() == len(x)-1
    assert not ll.calendar(x.index)[x.index.get_loc("2023-12-31 23:00")]


def test_power_counts_clocks_and_shared_shocks():
    t = pd.to_datetime(["2024-01-01 01:00", "2024-01-01 03:00", "2024-01-02 05:00"], utc=True)
    p = ll.power(t, True)
    assert p["effective"] == pytest.approx(9/(2.7+.45+.09))
    assert p["joint_lower"] == 0
    assert p["mde_bp"] > ll.power(t, False)["mde_bp"] > 10
    with pytest.raises(ValueError):
        ll.power(t.repeat(4), True)


def test_events_common_threshold_and_market_excludes_target():
    panel = {s: bars(24*22) for s in ll.PRIORITY}
    panel["ETHUSDT"]["close"] = 101.5
    f, counts = ll.events(panel)
    assert len(f["ETHUSDT"]) == 48
    assert f["ETHUSDT"].market.iloc[0] == pytest.approx(100)
    assert f["NEARUSDT"].market.iloc[0] == pytest.approx(350/3)
    assert counts.up.sum() == 48
    assert counts.down.sum() == 0


def test_preflight_blocks_zero_events():
    panel = {s: bars(24*22) for s in ll.PRIORITY}
    panel[ll.BTC]["close"] = 100.
    f, counts = ll.events(panel)
    assert ll.preflight(f, counts)["pass"] is False
