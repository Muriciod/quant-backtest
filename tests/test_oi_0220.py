import numpy as np
import pandas as pd
import pytest

from research import oi_0220 as oi


def example():
    t = pd.date_range("2023-12-01", periods=800, freq="h", tz="UTC")
    x = pd.DataFrame(dict(open=100., close=100., quote=1e6), index=t)
    x.iloc[749, 1] = 90
    return x, pd.Series(0., index=t)


def test_prefix_no_entry_or_current_shock_in_quantile():
    x, changes = example()
    cut = x.index[750]
    changes.loc[cut] = -100.
    original = oi.features(x, changes, x)
    assert original.loc[cut, "joint"]
    assert original.loc[cut, "price_cut"] == original.loc[cut, "oi_cut"] == 0
    assert original.loc[cut, "price"] == pytest.approx(-1000)
    assert original.loc[cut, "vol"] == pytest.approx(1000/np.sqrt(24))
    x.loc[cut:, ["open", "close", "quote"]] = 7
    changes.iloc[751:] = 123
    pd.testing.assert_frame_equal(original.loc[:cut], oi.features(x, changes, x).loc[:cut])


def test_quantile_needs_648_valid_changes_without_extension():
    x, changes = example()
    changes.iloc[750] = -100.
    changes.iloc[100:172] = np.nan
    assert oi.features(x, changes, x).joint.iloc[750]
    changes.iloc[172] = np.nan
    assert not oi.features(x, changes, x).eligible.iloc[750]
    changes.iloc[750] = np.nan
    assert not oi.features(x, changes, x).joint.iloc[750]


def test_entry_delays_never_use_reserve():
    t = pd.date_range("2024-12-31 13:00", periods=3, freq="h", tz="UTC")
    assert list(oi.calendar(t, 1)) == [True, True, False]
    assert list(oi.calendar(t, 2)) == [True, False, False]


def candidates(hours):
    t = pd.Timestamp("2024-03-01", tz="UTC")+pd.to_timedelta(hours, unit="h")
    return pd.DataFrame(dict(price=-100., change=-50., vol=50., liquidity=2e7, trend=True, regime=True,
                             joint=False, drop=True), index=t)


def test_no_reuse_overlap_or_future_control():
    x = candidates([0, 24, 48, 56, 72, 96, 120])
    x.iloc[2:6, x.columns.get_loc("joint")] = True
    result = oi.match(x)
    assert list(result.status) == ["paired", "overlap", "paired", "unmatched"]
    assert result.control.iloc[0] == x.index[1]
    assert result.control.iloc[2] == x.index[0]


@pytest.mark.parametrize("column,value", [("vol", 76), ("price", -65), ("liquidity", 4.1e7),
                                          ("trend", False), ("regime", False)])
def test_control_bands(column, value):
    x = candidates([0, 24])
    x.loc[x.index[0], column] = value
    x.loc[x.index[1], "joint"] = True
    assert oi.match(x).status.item() == "unmatched"


def test_control_must_finish_before_decision_and_match_utc_band():
    x = candidates([0, 20, 24])
    x.loc[x.index[0], "drop"] = False
    x.loc[x.index[-1], "joint"] = True
    assert oi.match(x).status.item() == "unmatched"
    x = candidates([0, 31])
    x.loc[x.index[-1], "joint"] = True
    assert oi.match(x).status.item() == "unmatched"


def test_cluster_window_not_chained():
    t = candidates([0, 0, 7, 8, 15, 16]).index
    assert list(oi.anchors(t)) == list(t[[0, 0, 0, 3, 3, 5]])


def test_power_groups_common_shocks_and_control_dates():
    t = candidates([0, 0, 24, 48]).index
    pairs = pd.DataFrame(dict(anchor=t, control=[t[0]]*4, vol=30., control_vol=40.))
    p = oi.power(pairs, True)
    assert p["net_sd"] == pytest.approx(np.sqrt(8)*30)
    assert p["excess_sd"] == pytest.approx(np.sqrt(8)*50)
    assert p["effective_excess"] == pytest.approx(9/(2.7+.9))
    assert p["effective_excess"] < p["effective_net"] < 3
    assert p["joint_lower"] < .8 and p["mde_bp"] > 20


def test_failure_precedence():
    assert oi.decision(False, True, True) == "D"
    assert oi.decision(True, True, False) == "B"
    assert oi.decision(True, False, True) == "B"
    assert oi.decision(True, True, True) == "evaluate"


def test_bootstrap_keeps_days_and_exactly_shared_counts():
    daily = pd.DataFrame({"eligible": 120, "joint": np.tile([0, 3], 183),
                          "paired": np.tile([0, 1], 183)}, index=oi.DAYS)
    ci = oi.frequency_intervals(daily)
    assert ci["joint"]["value"] == pytest.approx(.0125)
    for k in ("low", "high"):
        assert ci["joint"][k] == pytest.approx(3*ci["paired"][k])
    with pytest.raises(ValueError):
        oi.frequency_intervals(daily.iloc[1:])


def test_check_rejects_missing_or_duplicated_pairs():
    x = candidates([0, 24, 48, 72])
    x.iloc[2:, x.columns.get_loc("joint")] = True
    records = oi.match(x)
    oi.verify_pairs(x, records)
    with pytest.raises(ValueError):
        oi.verify_pairs(x, records.iloc[1:])
    records.loc[1, "control"] = records.control.iloc[0]
    with pytest.raises(ValueError):
        oi.verify_pairs(x, records)


def test_figure_distinguishes_pairs_and_shocks():
    from xml.etree import ElementTree
    from research.figures_0220 import render

    rows = pd.DataFrame([dict(symbol=s, month=m, joint=3, overlap=1, paired=1)
                         for s in oi.data.PRIORITY for m in range(1, 13)])
    stats = dict(counts=dict(groups=34, paired=60), power={
        "dependent": dict(mde_bp=67., net=.3, excess=.2),
        "independent": dict(mde_bp=64., net=.4, excess=.25)})
    svg = ElementTree.fromstring(render(rows, stats))
    labels = " ".join(svg.itertext())
    assert "34 grupos" in labels and "60 pares" in labels and "NEAR" in labels


def test_no_shocks_means_stop_without_labels(tmp_path):
    x = candidates([0, 24])
    counts = pd.DataFrame(dict(symbol="ETHUSDT", eligible=24, joint=0, paired=0), index=oi.DAYS)
    report = oi.summary(oi.match(x).assign(symbol="ETHUSDT"), counts, True, tmp_path)
    assert report["decision"] == "B" and report["retained"] == 0


def test_equal_reciprocal_distances_prefer_recent():
    x = candidates([0, 24, 48])
    x["price"] = [-80., -125., -100.]
    x.loc[x.index[2], "joint"] = True
    result = oi.match(x)
    assert result.control.item() == x.index[1]
    oi.verify_pairs(x, result)


def test_plot_when_no_pairs():
    from research.figures_0220 import render

    rows = pd.DataFrame([dict(symbol=s, month=m, joint=0, overlap=0, paired=0)
                         for s in oi.data.PRIORITY for m in range(1, 13)])
    stats = dict(counts=dict(groups=0, paired=0), power={
        "dependent": dict(mde_bp=None), "independent": dict(mde_bp=None)})
    assert "Sin pares" in render(rows, stats)


def test_exclusions_show_both_windows_affected_by_bad_scale():
    from research.oi_data_0220 import hourly

    t = pd.date_range("2024-01-01", periods=5, freq="h", tz="UTC")
    x = pd.DataFrame(dict(mark_close=100., volume=5.), index=t)
    data = np.full((60, 2), [100., 10000.])
    data[36, 1] = 8000.
    excluded = oi.exclusions(hourly(x, data), "BTCUSDT")
    assert list(excluded.time) == list(t[[0, 1, 3, 4]])
    assert excluded.iloc[-1].previous_error_bp == 2000
