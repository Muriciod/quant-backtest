from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quant_terminal.discovery.lab import data, training
from quant_terminal.discovery.lab.indicators import Panel


def clock(start, bars, step=1440):
    index = pd.date_range(start, periods=bars, freq=f"{step}min", tz="UTC")
    return SimpleNamespace(index=index, step=step)


def stop(panel):
    return int(panel.index[-1].timestamp() * 1000) + panel.step * data.MINUTE


def test_clock_only_recounts_daily_gap_without_access_to_prices():
    before = clock("2021-01-01", 1043)
    after = clock("2023-11-11", 51)
    cutoff = data.stamp(2024)
    assert stop(before) + data.DAY == cutoff - 51 * data.DAY
    alone = training.availability([after], "ridge", 3, cutoff)
    assert not alone["eligible"] and alone["samples"] == 0 and alone["reason"]
    info = training.availability([before, after], "ridge", 3, cutoff)
    assert info["eligible"] and info["samples"] == 976
    assert info["segment_samples"] == [976, 0]
    assert info["warmup"] == 62 and info["purge"] == 5


@pytest.mark.parametrize("model,minimum", [
    ("ridge", 64), ("logit", 64), ("tree", 128), ("boost", 256), ("hist", 256),
])
def test_inclusive_minimum_and_label_strictly_before_cutoff(model, minimum):
    panel = clock("2017-01-01", 67 + minimum)
    good = training.availability([panel], model, 3, stop(panel))
    assert good["eligible"] and good["samples"] == good["minimum"] == minimum
    short = training.availability([panel], model, 3, stop(panel) - data.DAY)
    assert not short["eligible"] and short["samples"] == minimum - 1


@pytest.mark.parametrize("step,bars,days,warmup,capacity,samples", [
    (1440, 1100, None, 62, 1033, 1033),
    (240, 5000, 730, 62, 4375, 4375),
    (60, 10000, 365, 168, 8755, 4096),
    (15, 5400, 365, 672, 4723, 4096),
    (5, 6200, 365, 2016, 4179, 4096),
    (1, 15000, 365, 10080, 4915, 4096),
])
def test_calendar_windows_keep_week_and_cap_short_grids(step, bars, days, warmup, capacity, samples):
    p = clock("2017-01-01", bars, step)
    info = training.availability([p], "ridge", 3, stop(p))
    assert (info["window_days"], info["warmup"]) == (days, warmup)
    assert (info["capacity"], info["samples"]) == (capacity, samples)


def test_clock_rejects_overlaps_mixed_intervals_and_reversed_segments():
    p = clock("2017-01-01", 150)
    for pair in ([p, p], [clock("2016-01-01", 150, 60), p], [p, clock("2016-01-01", 150)]):
        with pytest.raises(ValueError):
            training.availability(pair, "ridge", 3, stop(p))


def panel(start, prices, step=1440, missing=()):
    idx = clock(start, len(prices), step).index
    frame = pd.DataFrame(dict(open=prices, close=prices, high=prices+1, low=prices-1,
                              volume=1., quote=prices, buy=.5, count=1), index=idx)
    for key in ("open", "high", "low", "close"):
        frame["mark_" + key] = frame[key]
    frame.loc[idx[list(missing)], ["volume", "quote", "buy", "count"]] = 0
    return Panel(frame, step)


def test_daily_fit_uses_the_complete_segment_before_the_gap():
    before = panel("2021-01-01", 100 + np.sin(np.arange(1043)))
    after = panel("2023-11-11", 100 + np.cos(np.arange(80)))
    january = training.fit([before, after], "ridge", 3, data.stamp(2023)).info
    july = training.fit([before, after], "ridge", 3, data.stamp(2023) + 181 * data.DAY).info
    assert january["segment_samples"] == [663] and july["segment_samples"] == [844]
    assert january["last_label"] == int(before.index[729].timestamp())
    assert july["last_label"] == int(before.index[910].timestamp())
    fitted = training.fit([before, after], "ridge", 3, data.stamp(2024))
    info = fitted.info
    assert info["eligible"] and info["segment_samples"] == [976, 0]
    assert info["fits_ok"] == 1 and info["fits_failed"] == 0
    assert info["last_label"] == int(before.index[-1].timestamp())
    assert info["positive"] == pytest.approx((np.sin(np.arange(67, 1043)) >
                                              np.sin(np.arange(64, 1040))).mean())


def test_no_features_or_labels_bridge_the_gap():
    up = panel("2017-01-01", 100 + np.arange(140))
    down = panel("2018-01-01", 500 - np.arange(180))
    info = training.fit([up, down], "logit", 3, stop(down)).info
    assert info["eligible"] and info["segment_samples"] == [73, 113]
    assert info["class_counts"] == [113, 73]
    assert info["mean"][1] == pytest.approx(100 * 73 / 186)  # RSI 100 en alza, 0 en baja.
    assert info["mean"][5] == pytest.approx((2 * 73 + 100 * 113) / 186)


@pytest.mark.parametrize("negative,eligible", [(0, False), (7, False), (8, True)])
def test_classifier_requires_eight_observations_in_each_class(negative, eligible):
    prices = 300 + np.cumsum(np.where(np.arange(129) < 65 + negative, -1., 1.))
    p = panel("2017-01-01", prices)
    info = training.fit([p], "logit", 1, stop(p)).info
    assert info["samples"] == 64 and info["class_counts"] == [negative, 64 - negative]
    assert info["eligible"] is eligible
    assert info["fits_failed"] == int(not eligible) and bool(info["reason"]) != eligible


def test_ridge_needs_variation_but_not_two_signs():
    flat = panel("2017-01-01", np.full(131, 150.))
    up = panel("2017-01-01", 100 + np.arange(131))
    failed = training.fit([flat], "ridge", 3, stop(flat)).info
    assert not failed["eligible"] and "variación" in failed["reason"]
    good = training.fit([up], "ridge", 3, stop(up)).info
    assert good["eligible"] and good["classes"] == 1


def test_missing_flow_can_invalidate_the_calendar_estimate():
    p = panel("2017-01-01", 100 + np.arange(131), missing=[80])
    assert training.availability([p], "ridge", 3, stop(p))["eligible"]
    info = training.fit([p], "ridge", 3, stop(p)).info
    assert not info["eligible"] and info["fits_failed"] == 1
    assert info["samples"] == 63 and info["missing"] == 1 and info["reason"]


def test_latest_valid_rows_are_capped_once_per_asset_after_exclusions():
    up = panel("2017-01-01", 100 + np.arange(3000), 60)
    down = panel("2017-07-01", 5000 - np.arange(2000), 60, missing=[700])
    info = training.fit([up, down], "logit", 3, stop(down)).info
    assert info["samples"] == 4096 and info["missing"] == 1
    assert info["segment_samples"] == [2270, 1826]
    assert info["class_counts"] == [1826, 2270]


def test_refuses_training_on_exterior_or_invalid_cutoff():
    p = clock("2023-01-01", 510)
    for cutoff in (data.stamp(2024) + data.DAY, data.stamp(2024) - 1):
        with pytest.raises(ValueError):
            training.availability([p], "logit", 3, cutoff)


@pytest.mark.parametrize("name", ["ridge", "logit", "tree", "boost", "hist"])
def test_frozen_fit_and_predictions_are_invariant_to_changes_in_the_future(name):
    prices = 100 + 5 * np.sin(np.arange(480) / 3)
    first = panel("2017-01-01", prices)
    prices[420:] += 3000
    changed = panel("2017-01-01", prices)
    cutoff = data.stamp(2017) + 360 * data.DAY
    a = training.fit([first], name, 3, cutoff)
    b = training.fit([changed], name, 3, cutoff)
    assert a.info == b.info and a.info["eligible"]
    assert a.info["last_label"] == cutoff // 1000 - 86400
    initial, info = a.predict(first, 360, 420)
    rest, later = a.predict(first, 420, 480)
    altered, _ = b.predict(changed, 360, 480)
    assert np.array_equal(initial, altered[:60])
    assert later["last_label"] == info["last_label"] < info["first_test"] < later["first_test"]
    assert info["mean"] == later["mean"] == a.info["mean"]
    assert info["predictions"] == 60 and info["evaluated"] == 55
    assert info["abstentions"] == 60 - np.count_nonzero(initial)
    assert set(np.unique(rest)) <= {-1, 0, 1}
    assert (info["brier"] is None) == (name == "ridge")
    assert np.count_nonzero(initial)


def test_abstains_after_a_failed_fit_without_learning_from_the_test():
    p = panel("2017-01-01", 100 + np.arange(200))
    failed = training.fit([p], "logit", 3, data.stamp(2017) + 150 * data.DAY)
    side, info = failed.predict(p, 150, 200)
    assert not side.any() and info["abstentions"] == 50 and info["predictions"] == 0
    assert info["fits_failed"] == 1 and not info["eligible"] and info["reason"]


def test_no_prediction_before_the_cutoff_or_across_a_change_of_interval():
    p = panel("2017-01-01", 100 + np.arange(200))
    fitted = training.fit([p], "ridge", 3, data.stamp(2017) + 150 * data.DAY)
    with pytest.raises(ValueError):
        fitted.predict(p, 149, 200)
    with pytest.raises(ValueError):
        fitted.predict(panel("2018-01-01", 100 + np.arange(200), 60), 168, 200)


def test_prediction_after_gap_rewarms_features_and_excludes_zero_volume():
    before = panel("2017-01-01", 100 + np.arange(300))
    after = panel("2018-01-01", 100 + np.arange(100), missing=[80])
    fitted = training.fit([before], "ridge", 3, stop(before))
    side, info = fitted.predict(after, 0, 100)
    assert not side[:62].any() and not side[80]
    assert info["predictions"] == 37 and info["evaluated"] == 32
    assert info["abstentions"] == 100 - np.count_nonzero(side)


def test_small_ridge_forecast_abstains_despite_full_coverage():
    p = panel("2017-01-01", 10000 + np.arange(240))
    fitted = training.fit([p], "ridge", 3, data.stamp(2017) + 200 * data.DAY)
    side, info = fitted.predict(p, 200, 240)
    assert info["predictions"] == 40 and info["abstentions"] == 40
    assert not side.any() and info["eligible"]
    errors = [6 / (10000 + i - 6) - 3 / (10000 + i + 2) for i in range(200, 235)]
    assert info["simple_mse"] == pytest.approx(np.mean(np.square(errors)))
    assert info["mse"] >= 0


def test_simple_classifier_reference_uses_only_labels_closed_inside_the_period():
    before = panel("2017-01-01", 100 + np.sin(np.arange(300)))
    after = panel("2018-01-01", 100 + np.arange(100))
    fitted = training.fit([before], "logit", 3, stop(before))
    _, info = fitted.predict(after, 62, 90)
    assert info["evaluated"] == 23
    assert info["simple_brier"] == pytest.approx(.45 ** 2)
    _, small = fitted.predict(after, 90, 95)
    assert small["evaluated"] == 0 and small["simple_brier"] is small["brier"] is None


def test_no_complete_vector_after_gap_means_explained_abstention():
    before = panel("2017-01-01", 100 + np.arange(300))
    after = panel("2018-01-01", 100 + np.arange(50))
    fitted = training.fit([before], "ridge", 3, stop(before))
    side, info = fitted.predict(after, 0, 50)
    assert info["fits_ok"] == 1 and not info["eligible"] and info["reason"]
    assert not side.any() and info["abstentions"] == 50 and info["predictions"] == 0


@pytest.mark.parametrize("stage", ["fit", "predict"])
def test_estimator_failure_never_authorizes_a_rule_or_leaks_error_details(monkeypatch, stage):
    from sklearn.linear_model import Ridge

    def fail(*args):
        raise RuntimeError("contenido privado")

    monkeypatch.setattr(Ridge, stage, fail)
    p = panel("2017-01-01", 100 + np.arange(200))
    model = training.fit([p], "ridge", 3, data.stamp(2017) + 150 * data.DAY)
    side, info = model.predict(p, 150, 200)
    assert not info["eligible"] and not side.any()
    assert info["fits_failed"] == int(stage == "fit") and info["predictions"] == 0
    assert "RuntimeError" in info["reason"] and "privado" not in info["reason"]
