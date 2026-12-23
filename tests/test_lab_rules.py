"""Contrato de ASD-06 y causalidad en tramos inventados, sin datos de mercado."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest


def candles(step=15, n=100, start="2019-01-01", prices=None):
    rng = np.random.default_rng(3306)
    close = np.asarray(prices, dtype=float) if prices is not None else 100 + rng.normal(size=n).cumsum()
    n = len(close)
    index = pd.date_range(start, periods=n, freq=f"{step}min", tz="UTC")
    opening = np.r_[close[0], close[:-1]]
    volume = rng.uniform(10, 40, n)
    frame = pd.DataFrame(dict(open=opening, high=np.maximum(opening, close) + .5,
                              low=np.minimum(opening, close) - .5, close=close,
                              volume=volume, quote=volume * close,
                              buy=volume * rng.uniform(.2, .8, n), count=rng.integers(1, 120, n)),
                         index=index)
    for key in ("open", "high", "low", "close"):
        frame["mark_" + key] = frame[key]
    return frame


def test_library_is_versioned_editable_and_has_no_invented_private_strategy():
    path = Path(__file__).resolve().parents[1] / "quant_terminal/discovery/lab/strategy.schema.json"
    assert path.is_file(), "Falta el JSON Schema de ASD-06"
    schema = json.loads(path.read_text(encoding="utf8"))
    from quant_terminal.discovery.lab import rules, templates

    library = templates.library()
    assert len(library) == len({r["id"] for r in library}) == len({rules.fingerprint(r) for r in library}) == 14
    assert all("ANASHEI" not in r["name"].upper() for r in library)
    assert schema["properties"]["schema"]["const"] == 1
    assert schema["additionalProperties"] is False
    for rule in library:
        assert set(rule) == set(schema["required"]) == set(schema["properties"])
        assert rules.loads(json.dumps(rule)) == rule
        assert templates.make(rule["name"], rule["style"], rule["step"]) == rule
        assert templates.make(rule["id"], rule["style"], rule["step"]) == rule
    library[0]["long"]["trigger"] = None
    assert templates.library()[0]["long"]["trigger"] is not None


@pytest.fixture
def api():
    from quant_terminal.discovery.lab import indicators, rules, templates
    return indicators, rules, templates


def compare(left, op, right):
    return dict(op=op, left=left, right=right)


def single(api, trigger, **changes):
    _, _, templates = api
    side = dict(trigger=trigger, setup=None, confirm=None, invalidation=None, abstain=None)
    return templates.library()[0] | dict(direction="long", long=side) | changes


@pytest.mark.parametrize("field,value", [
    ("schema", True), ("market", "spot"), ("name", "<script>"), ("origin", "unknown"),
    ("id", "../nuevo"), ("version", 1.0), ("assets", ["BTC", "BTC"]), ("assets", ["BTCUSDT"]),
    ("step", 1), ("step", True), ("style", "position"), ("context", [60, 60]),
    ("context", [15]), ("context", [30]), ("context", [[]]), ("hold", 97),
    ("risk_bp", 26), ("risk_bp", False), ("partial", 1), ("atr_mult", float("inf")),
    ("reward", 0), ("cooldown", -1), ("stop", "none"), ("entry", "close"),
    ("direction", []), ("data", ["oi"]), ("python", "import os"),
])
def test_contract_is_closed(api, field, value):
    _, rules, templates = api
    with pytest.raises(ValueError):
        rules.validate(templates.library()[0] | {field: value})


@pytest.mark.parametrize("node", [
    None, [], {"op": "not"}, {"op": []}, {"op": "and", "args": []},
    compare("unknown", "gt", 1), compare("ema:0", "gt", 2), compare("ema:251", "gt", 2),
    compare("vwap_day:3", "gt", 2), compare("close", "gt", "volume"),
    compare("rsi:14", "ge", 101), compare("atr:14", "gt", True),
    compare("ema:20@5", "gt", 2), compare("close@1440", "gt", 2),
    compare("oi", "gt", 3), compare("funding", "gt", 1), compare("mark_close", "gt", 1),
    compare("depth", "gt", 3), compare("footprint", "gt", 1),
    compare("close", "gt", float("nan")), compare("high", "lt", "low") | {"code": "print()"},
    dict(op="window", zone="America/New_York", start="24:00", end="13:00"),
    dict(op="within", bars=0, arg=compare("close", "gt", 5)),
    dict(op="retest", level="rsi:14", side="long", bars=2),
])
def test_invalid_expressions_are_rejected_even_for_an_inactive_direction(api, node):
    _, rules, _ = api
    with pytest.raises(ValueError):
        rules.validate(single(api, node, direction="short"))


def test_cycles_depth_and_duplicate_json_keys_are_rejected(api):
    _, rules, templates = api
    cycle = dict(op="not")
    cycle["arg"] = cycle
    deep = compare("close", "gt", 4)
    for _ in range(9):
        deep = dict(op="not", arg=deep)
    left, right = [], []
    left.append(left)
    right.append(right)
    time_cycle = dict(op="window", zone="UTC", start=left, end=right)
    for bad in cycle, deep, time_cycle:
        with pytest.raises(ValueError):
            rules.validate(single(api, bad))
    serialized = json.dumps(templates.library()[0])
    with pytest.raises(ValueError):
        rules.loads('{"step": 15,' + serialized[1:])
    with pytest.raises(ValueError):
        rules.loads("[" * 1100 + "]" * 1100)


def test_human_and_generated_proposals_share_one_identity_and_signals(api):
    _, rules, templates = api
    original = templates.library()[0]
    edited = original | dict(origin="codex", id="otra", name="Nueva", version=2,
                             assets=original["assets"][::-1], hypothesis="Hipótesis diferente")
    assert rules.fingerprint(original) == rules.fingerprint(edited)
    assert rules.fingerprint(original) != rules.fingerprint(original | {"risk_bp": 1})
    frame = candles()
    pd.testing.assert_frame_equal(rules.signals(original, frame), rules.signals(edited, frame))


def test_modes_and_explicit_incompatibilities(api):
    _, rules, templates = api
    donchian = templates.library()[6]["id"]
    for style, steps in rules.STEPS.items():
        for step in steps:
            rule = templates.make(donchian, style, step)
            assert rules.validate(rule)["step"] == step
    for name, style, step in ((donchian, "scalp", 60), ("ANASHEI", "day", 15),
                              ("ICT SILVER BULLET", "swing", 1440),
                              ("OPENING RANGE BREAKOUT", "day", 60)):
        with pytest.raises(ValueError):
            templates.make(name, style, step)


def test_signal_prefix_is_invariant_even_at_partial_context_end(api):
    indicators, rules, templates = api
    panels = {}
    for rule in templates.library():
        step = rule["step"]
        if step not in panels:
            rng = np.random.default_rng(3306)
            prices = 100 * np.exp(np.cumsum(rng.normal(0, .004, size=12000)))
            data = candles(step, prices=prices)
            for field, sign, bound in (("high", 1, np.maximum), ("low", -1, np.minimum)):
                wick = rng.uniform(.0001, .002, len(data))
                data[field] = bound(data.open, data.close) * (1 + sign * wick)
                data["mark_" + field] = data[field]
            panels[step] = indicators.Panel(data, step), data.iloc[:1197]
        panel, prefix = panels[step]
        full = rules.signals(rule, panel)
        for key in ("long", "short", "exit_long", "exit_short"):
            assert full[key].dtype == bool and full[key].any(), (rule["id"], key)
        assert not (full.long & full.short).any()
        assert set(full.columns) == {"long", "short", "exit_long", "exit_short", "atr",
                                     "support", "resistance", "trend", "volatility"}
        pd.testing.assert_frame_equal(full.iloc[:len(prefix)], rules.signals(rule, prefix), check_exact=True)


def test_segment_validation_and_panel_ownership(api):
    indicators, rules, _ = api
    frame = candles()
    for bad in [frame.drop(frame.index[2]), frame.tz_localize(None), frame.iloc[::-1],
                frame.assign(buy=-1), frame.assign(volume=np.nan), frame.assign(mark_low=0),
                frame.drop(columns=["count"]), frame.shift(freq="1min")]:
        with pytest.raises(ValueError):
            indicators.Panel(bad, 15)
    panel = indicators.Panel(frame, 15)
    before = frame.close.copy()
    frame["close"] = 5
    pd.testing.assert_series_equal(panel.get("close"), before)
    with pytest.raises(ValueError):
        rules.signals(single(api, compare("close", "gt", 5)), indicators.Panel(candles(60), 60))


def test_higher_bar_is_visible_only_at_its_close_and_never_partial(api):
    indicators, rules, _ = api
    frame = candles(prices=[100, 101, 102, 103, 105, 106, 107, 96, 105])
    panel = indicators.Panel(frame, 15)
    np.testing.assert_allclose(panel.get("close@60"), [np.nan] * 3 + [103] * 4 + [96, 96])
    assert panel.get("close@60").index.equals(frame.index)
    assert indicators.Panel(frame.iloc[1:], 15).get("close@60").iloc[:6].isna().all()
    rule = single(api, dict(op="not", arg=compare("close@60", "lt", 100)), context=[60, 240])
    assert rules.signals(rule, panel).long.tolist() == [False] * 3 + [True] * 4 + [False] * 2


def test_aggregation_keeps_only_complete_utc_groups_including_marks(api):
    indicators, _, _ = api
    frame = candles(prices=[99, 97, 98, 104, 103, 105, 99, 101, 110])
    frame["count"] = 5
    frame["mark_high"] += 1
    reduced = indicators.aggregate(frame.drop(frame.index[1]), 15, 60)
    assert reduced.index.tolist() == [frame.index[4]]
    assert reduced.iloc[0][["open", "high", "low", "close", "count", "mark_high"]].tolist() == [
        104, 105.5, 98.5, 101, 20, 106.5]
    with pytest.raises(ValueError):
        indicators.aggregate(frame.iloc[[0, 0, 2, 3]], 15, 60)
    with pytest.raises(ValueError):
        indicators.aggregate(frame, 15, 5)
    frame.iloc[2, frame.columns.get_loc("mark_high")] = np.nan
    with pytest.raises(ValueError):
        indicators.aggregate(frame, 15, 60)


def test_known_measurements_and_validated_indicator_catalog(api):
    indicators, _, _ = api
    frame = candles(prices=[100, 102, 98, 101, 99])
    frame["volume"] = [10, 30, 20, 40, 10]
    frame["quote"] = frame.volume * frame.close
    frame["buy"] = [4, 10, 15, 23, 7]
    panel = indicators.Panel(frame, 15)
    assert panel.get("sma:2").iloc[2] == 100
    assert panel.get("std:2").iloc[2] == 2
    assert panel.get("atr:2").iloc[2] == 4
    assert panel.get("ema:3").iloc[2] == 99.5
    assert panel.get("rsi:2").iloc[2] == pytest.approx(100 / 3)
    assert panel.get("vwap_day").iloc[1] == 101.5
    assert panel.get("relative:2").iloc[2] == pytest.approx(1960 / 2030)
    assert panel.get("donchian_high:2").iloc[2] == 102.5
    assert panel.get("cvd").iloc[2] == -2
    assert panel.get("delta").tolist() == [-2, -10, 10, 6, 4]
    assert panel.get("obv").tolist() == [0, 30, 10, 50, 40]
    assert panel.get("flow").iloc[2] == .5
    assert panel.get("close@60").iloc[3] == 101
    assert panel.get("delta@60").iloc[3] == 4
    full = indicators.Panel(candles(n=600), 15)
    for name in indicators.UNITS:
        ref = name + (f":{indicators.PERIODS[name]}" if name in indicators.PERIODS else "")
        assert len(full.get(ref)) == 600


def test_sessions_require_observed_start_and_pivot_requires_right_bars(api):
    indicators, _, _ = api
    frame = candles(start="2019-01-06 23:30", prices=[10, 11, 12, 11, 10, 11])
    frame["high"] = [10.5, 11.5, 13.5, 12.5, 11.5, 12.5]
    panel = indicators.Panel(frame, 15)
    for name in ("vwap_day", "vwap_week"):
        assert panel.get(name).iloc[:2].isna().all()
        assert panel.get(name).iloc[2] == pytest.approx(12)
    assert panel.get("resistance").iloc[:4].isna().all()
    assert panel.get("resistance").iloc[4] == 13.5


@pytest.mark.parametrize("date,hour", [("2019-03-08", 15), ("2019-03-11", 14),
                                       ("2019-11-01", 14), ("2019-11-04", 15)])
def test_new_york_clock_at_signal_close_and_opening_range(api, date, hour):
    indicators, rules, _ = api
    frame = candles(start=date, n=96)
    window = dict(op="window", zone="America/New_York", start="10:00", end="11:00")
    mask = rules.signals(single(api, window), frame).long
    first = hour * 4 - 1
    assert np.flatnonzero(mask).tolist() == list(range(first, first + 4))
    level = indicators.Panel(frame, 15).get("opening_high")
    assert level.iloc[:first].isna().all()
    assert level.iloc[first] == frame.high.iloc[first - 1:first + 1].max()


def test_sequences_are_ordered_expire_and_abstention_does_not_force_an_exit(api):
    _, rules, _ = api
    frame = candles(prices=[9, 10, 11, 12, 13, 14, 15, 16])
    first = compare("close", "cross_up", 10)
    then = dict(op="consecutive", bars=2, arg=compare("close", "gt", 9))
    rule = single(api, dict(op="sequence", first=first, then=then, bars=3))
    assert np.flatnonzero(rules.signals(rule, frame).long).tolist() == [3, 4, 5]
    rule["long"].update(abstain=compare("close", "eq", 12), invalidation=compare("close", "ge", 14))
    out = rules.signals(rule, frame)
    assert np.flatnonzero(out.long).tolist() == [4]
    assert np.flatnonzero(out.exit_long).tolist() == [5, 6, 7]
    rule["long"].update(trigger=dict(op="within", arg=first, bars=2), abstain=None)
    assert np.flatnonzero(rules.signals(rule, frame).long).tolist() == [2, 3]


def test_retest_freezes_prior_level_and_consumes_first_visit(api):
    _, rules, _ = api
    frame = candles(prices=[8, 10, 12, 12, 11, 11, 11])
    trigger = dict(op="retest", level="donchian_high:2", side="long", bars=3)
    rule = single(api, trigger)
    assert np.flatnonzero(rules.signals(rule, frame).long).tolist() == [4]
    trigger["bars"] = 1
    assert not rules.signals(rule, frame).long.any()


def test_regimes_only_use_preceding_complete_days(api):
    _, rules, _ = api
    frame = candles(prices=np.repeat(np.arange(100, 125), 96))
    rule = single(api, compare("close", "gt", 1))
    out = rules.signals(rule, frame)
    assert set(out.trend.iloc[:21 * 96]) == {"unknown"}
    assert set(out.trend.iloc[21 * 96:]) == {"up"}
    assert set(out.volatility.iloc[21 * 96:]) == {"low"}
    assert out.long.all()


def test_trend_boundaries_and_daily_clock(api):
    indicators, _, _ = api
    prices = [100] * 20 + [110, 105, 89, 130]
    labels = indicators.Panel(candles(1440, prices=prices), 1440).regimes()
    assert labels.trend.iloc[-3:].tolist() == ["transition", "flat", "down"]


def test_reject_wrong_units_and_incomplete_reference_chains(api):
    indicators, rules, _ = api
    frame = candles()
    with pytest.raises(ValueError):
        indicators.Panel(frame.assign(quote=frame.volume), 15)
    for ref in ("bos", "sweep", "choch", "block", "equal_high", "equal_low"):
        negative = dict(op="not", arg=compare(ref, "gt", 0))
        assert not rules.signals(single(api, negative), frame.iloc[:3]).long.any()


def test_cold_context_and_equal_signals_cannot_grant_a_direction(api):
    _, rules, _ = api
    frame = candles(n=3)
    side = compare("close", "gt", 0)
    rule = single(api, side, direction="both")
    rule["short"] = rule["long"].copy()
    out = rules.signals(rule, frame)
    assert not out.long.any() and not out.short.any()
    rule["short"]["trigger"] = compare("ema:14@240", "gt", 0)
    out = rules.signals(rule, frame)
    assert out.long.all() and not out.short.any()


def test_a_cancelled_sequence_cannot_be_reused(api):
    _, rules, _ = api
    frame = candles(prices=[99, 102, 103, 101, 105])
    trigger = dict(op="sequence", first=compare("close", "eq", 102),
                   then=compare("close", "gt", 100), bars=4)
    rule = single(api, trigger)
    rule["long"]["invalidation"] = compare("close", "eq", 101)
    out = rules.signals(rule, frame)
    assert out.long.tolist() == [False, False, True, False, False]
    assert out.exit_long.tolist() == [False, False, False, True, False]


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("tail,entry,invalid", [
    ([98, 97, 95, 96, 97], False, True),
    ([98, 97, 95, 96, 99], True, False),
    ([98, 99], True, False),
    ([98, 98.25, 98.5, 97, 98.25], False, True),
    ([98, 97, 95, 96, 97, 99], False, False),
])
def test_failed_breakout_keeps_the_original_level_for_both_decisions(api, side, tail, entry, invalid):
    _, rules, templates = api
    # Soporte 98,75 confirmado en la quinta barra. La recuperación exige superar ese precio.
    prices = np.array([101, 100, 99, 100, 101, 101, 101, 101, 101] + tail, float)
    if side == "short":
        prices = 200 - prices
    frame = candles(prices=prices).assign(open=prices, high=prices + .25, low=prices - .25)
    frame.iloc[-1, frame.columns.get_loc("open")] += -.1 if side == "long" else .1
    rule = templates.make("failed_breakout", "day", 15) | dict(direction=side)
    result = rules.signals(rule, frame)
    assert result[side].tolist() == [False] * (len(prices) - 1) + [entry]
    assert result["exit_" + side].iloc[-1] == invalid


def test_fingerprint_tracks_only_active_exit_parameters(api):
    _, rules, templates = api
    reaction = templates.make("reaction", "day", 15)
    for stop, target in (("structure", "structure"), ("atr", "structure"),
                         ("structure", "fixed"), ("atr", "fixed")):
        rule = reaction | dict(stop=stop, target=target)
        key = rules.fingerprint(rule)
        assert (key == rules.fingerprint(rule | {"reward": 4.0})) == (target == "structure")
        assert (key == rules.fingerprint(rule | {"atr_mult": 3.0})) == (stop == "structure")


@pytest.mark.parametrize("first,last,trend", [
    (1, 1.05, "flat"), (1, .95, "flat"), (.59, .649, "transition"), (.53, .477, "transition"),
    (1, 1.05000000001, "transition"), (1, .94999999999, "transition"),
    (.59, .649000001, "up"), (.53, .476999999, "down"),
])
def test_decimal_regime_thresholds(api, first, last, trend):
    indicators, _, _ = api
    frame = candles(1440, prices=[first] * 20 + [last, first])
    frame["low"] = frame["mark_low"] = np.minimum(frame.open, frame.close) * .99
    assert indicators.Panel(frame, 1440).regimes().trend.iloc[-1] == trend


@pytest.mark.parametrize("extreme", ["high", "low"])
@pytest.mark.parametrize("size,expected", [(2, 1), (2.01, 1), (3, 0)])
def test_equal_extremes_wait_for_a_second_confirmed_pivot(api, extreme, size, expected):
    indicators, rules, _ = api
    frame = candles(prices=[100] * 9)
    sign = 1 if extreme == "high" else -1
    frame[extreme] = 100 + sign * np.array([.5, 1, 2, 1, .5, 1, size, 1, .5])
    ref = "equal_" + extreme
    series = indicators.Panel(frame, 15).get(ref)
    assert series.iloc[:8].isna().all()
    assert series.iloc[-1] == expected
    inverted = dict(op="not", arg=compare(ref, "eq", 1))
    assert rules.signals(single(api, inverted), frame).long.tolist() == [False] * 8 + [not expected]


@pytest.mark.parametrize("field", ["high", "mark_high", "volume", "count"])
def test_aggregation_rejects_corrupt_components_before_reducing(api, field):
    indicators, _, _ = api
    frame = candles(n=4)
    frame.iloc[1, frame.columns.get_loc(field)] = 1 if field.endswith("high") else -1
    with pytest.raises(ValueError):
        indicators.aggregate(frame, 15, 60)
