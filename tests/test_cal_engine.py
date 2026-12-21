"""CAL-032. Solo usa semillas de desarrollo."""
from collections import Counter

import numpy as np
import pytest

from quant_terminal.discovery.multi import composer, search


def schedule(version):
    from quant_terminal.discovery.diagnosis.engine import propose
    seen, rows, offset = set(), [], 0
    for size in (12, 8):
        batch = propose(version, 3050100, 0, [60, 240], rows, seen, offset, size)
        offset += size+len(batch["duplicates"])
        for item in batch["rules"]:
            rows.append(item | dict(score=10.-item["ordinal"], signature=str(item["ordinal"]), active=True))
    return [r["rule"] for r in rows]


def test_old_schedule_cannot_draw_flow_before_its_mutating_slot():
    seen = set()
    rows = search.propose(dict(seed=3050100), 0, [60, 240], [], seen, 0, 12)["rules"]
    for i, item in enumerate(rows):
        item["score"] = 10.-i
    second = search.propose(dict(seed=3050100), 0, [60, 240], rows, seen, 12, 8)
    assert composer.propose(3050100, 0, 17, [60, 240])["family"] == "flow"
    assert "flow" not in [r["rule"]["family"] for r in rows+second["rules"]]
    assert schedule("0.31.0") == [r["rule"] for r in rows+second["rules"]]


def test_initial_coverage_does_not_depend_on_truth_or_force_selection():
    rules = schedule("0.32.0")
    assert len(rules) == 20
    assert {r["family"] for r in rules[:12]} == composer.G["families"].keys()
    assert {r["asset"] for r in rules[12:]} >= set(composer.G["assets"][1:])
    assert any(r["model"] != "rule" or r["meta"] == "pair" for r in rules)
    assert search.selected([dict(rule=r, eligible=False) for r in rules]) is None


def test_identical_trajectories_cannot_monopolize_parent_slots():
    from quant_terminal.discovery.diagnosis.engine import parents
    base = composer.baseline()
    rows = [dict(signature="same", score=10., rule=base, ordinal=i, active=True) for i in range(20)]
    rows.append(dict(signature="other", score=9., rule=base, ordinal=20, active=True))
    rows.append(dict(signature="empty", score=0., rule=base, ordinal=21, active=False))
    assert [r["ordinal"] for r in parents(rows)] == [0, 20]


@pytest.mark.parametrize("case", ["long", "short", "both", "localized", "interaction", "hidden", "iid"])
def test_observable_plants_and_inaccessible_oracle(case):
    from quant_terminal.discovery.diagnosis.panels import generate
    from quant_terminal.discovery.multi.contract import windows
    data, truth = generate(case, 3200001, "development")
    assert set(data) == {60, 240}
    a, b = windows("demo", 0)[-1]
    known = truth.rule
    planted = truth.direction[a:b-36]
    if case in ("hidden", "iid"):
        assert known is None
        assert planted.any() == (case == "hidden")
        return
    pred, _, _ = composer.signals(composer.Panel(data), known, a, b)
    if case == "interaction":
        assert known["confirm"] == ["volume"]
        assert (np.sign(pred[:-36]) == planted).mean() < 1
        assert np.all(np.sign(pred[:-36])[pred[:-36] != 0] == planted[pred[:-36] != 0])
    else:
        assert np.mean(np.sign(pred[:-36]) == planted) > .97
    assert np.count_nonzero(pred) >= 12
    if case == "localized":
        assert np.count_nonzero(np.any(pred, axis=0)) == 1


def test_synthetic_quarters_match_their_hour_and_do_not_carry_future_markers():
    from quant_terminal.discovery.diagnosis.panels import generate
    from quant_terminal.discovery.multi.data import aggregate
    data, truth = generate("both", 3200001, "development", quarters=True)
    assert set(data) == {15, 60, 240}
    for k, v in aggregate(data[15], 4).items():
        np.testing.assert_array_equal(data[60][k], v)
    assert not any(k in data[60] for k in ("case", "truth", "scenario", "seed", "label"))
    assert truth.direction.shape == (1512, 5)
    with pytest.raises(ValueError):
        generate("history", 3200001, "development")
    with pytest.raises(ValueError):
        generate("both", 3200001, "development", design="history")


def test_prefix_search_has_no_scenario_seed_or_labels_and_uses_purged_fits(monkeypatch):
    from quant_terminal.discovery.diagnosis import engine
    from quant_terminal.discovery.diagnosis.panels import generate
    from quant_terminal.discovery.multi.contract import windows
    from quant_terminal.discovery.multi.campaign import Prices
    from quant_terminal.discovery.workers import initialize
    initialize()
    frames, _ = generate("both", 3200001, "development")
    end = windows("demo", 0)[-1][0]
    prefix = Prices({}, frames).prefix(end).frames
    with pytest.raises(ValueError):
        engine.select(frames, "demo", 0, "0.31.0", 3050100, (12, 8))
    with pytest.raises(ValueError):
        engine.select(prefix | {"scenario": "both"}, "demo", 0, "0.31.0", 3050100, (12, 8))
    with pytest.raises(ValueError):
        engine.select(prefix | {60: prefix[60] | {"seed": 3200001}}, "demo", 0, "0.31.0", 3050100, (12, 8))
    fit = composer._fit
    checked = []
    def observe(rule, train, y, test, info):
        assert set(rule) == {"model", "level"} and not info
        assert train.shape[1] == test.shape[1] == 8 and y.ndim == 1
        checked.append(len(train))
        return fit(rule, train, y, test, info)
    monkeypatch.setattr(composer, "_fit", observe)
    rows = engine.select(prefix, "demo", 0, "0.31.0", 3050100, (12, 8))
    assert checked and len(rows["trials"]) == 20
    assert len(rows["batches"]) == 2 and rows["stats"]["done"] == 20
    assert all(r["trained_before"] for r in rows["trials"])
    expected = search.selected(rows["trials"])
    assert rows["chosen"] == expected
    assert not any("seed" in row or "scenario" in row for row in rows["trials"])


def test_injection_can_win_lose_or_abstain_and_does_not_change_primary():
    from quant_terminal.discovery.diagnosis.engine import insert
    a = dict(ordinal=0, rule=composer.baseline(), score=10, eligible=True)
    b = dict(ordinal=1, rule=composer.baseline("ETH"), score=2, eligible=True)
    causal = dict(rule=composer.baseline("LINK"), eligible=True, score=11)
    assert insert([a,b], causal)["rule"] == causal["rule"]
    assert insert([a,b], causal | {"score": 9}) == a
    assert insert([a,b], causal | {"score": 10}) == a
    assert insert([a,b], b | {"score": 11}) == a
    assert insert([a | {"eligible": False},b], causal | {"eligible": False}) is None
    assert search.selected([a,b]) == a and "ordinal" not in causal


def test_defective_panels_fail_even_when_strategy_would_abstain():
    from quant_terminal.discovery.diagnosis import engine
    from quant_terminal.discovery.diagnosis.panels import generate
    from quant_terminal.discovery.multi.campaign import Prices
    frame, _ = generate("iid", 3200001, "verification")
    prefix = Prices({}, frame).prefix(936).frames
    for name in ("open", "mark_open", "mark_low", "funding_delay_ms"):
        changed = {**prefix[60], name: prefix[60][name].copy()}
        changed[name][-1,0] = np.nan
        with pytest.raises(ValueError):
            engine.validate(prefix | {60: changed}, 936)
    with pytest.raises(ValueError):
        engine.validate({60: {k:v[:-1] for k,v in prefix[60].items()}, 240: prefix[240]}, 936)


@pytest.mark.parametrize("model", ["rule", "ridge", "hist", "boost"])
def test_direction_and_model_are_signed_once_with_full_trace(model):
    from quant_terminal.discovery.diagnosis.panels import generate
    from quant_terminal.discovery.diagnosis.trace import explain
    from quant_terminal.discovery.workers import initialize
    initialize()
    for label, wanted, forbidden in [("long", "Long", "Short"), ("short", "Short", "Long")]:
        data, truth = generate(label, 3200001, "development")
        p = composer.Panel(data)
        rule = composer.compose(truth.rule, model=model)
        d = explain(p, rule, (936, 1128), "demo")
        assert d["metrics"]["count"] > 0 and d["metrics"][forbidden.lower()] == 0
        assert d["metrics"] == search.window(p, {"design":"demo"}, (936,1128), rule, Counter())["base"]
        assert sum(r["stages"]["executed"] for r in d["cells"]) == d["metrics"]["count"]
        cell = next(r for r in d["cells"] if r["direction"] == wanted and r["stages"]["executed"])
        example = cell["example"]
        assert example["entry"]-example["available"] == 3600
        assert example["available"]-example["open"] == 3600
        assert example["context_available"] <= example["available"]
        assert example["expected_bp"] * (1 if label == "long" else -1) > 0
        assert cell["hours"] > 0 and cell["rates"]["executed"] > 0
        if model != "rule":
            assert example["raw_bp"]*example["expected_bp"] > 0
            assert d["trained_until"] < 936


def test_pair_conflicts_and_retest_respect_original_funnel():
    from quant_terminal.discovery.diagnosis.panels import generate
    from quant_terminal.discovery.diagnosis.trace import explain
    data, _ = generate("both", 3200004, "development")
    p = composer.Panel(data)
    for rule in (composer.compose(composer.baseline("ETH"), family="flow", meta="pair", confirm=["volume"]),
                 composer.compose(composer.baseline(), family="breakout", trigger="retest"),
                 composer.compose(composer.baseline(), family="sweep", trigger="choch", context="market"),
                 composer.compose(composer.baseline(), family="rsi", trigger="roc", confirm=["volume","discount"])):
        d = explain(p, rule, (936,1128), "demo")
        expected, _, info = composer.signals(p,rule,936,1128)
        assert d["funnel"] == info["funnel"]
        assert sum(c["stages"]["selected"] for c in d["cells"]) == np.count_nonzero(expected)
        assert sum(sum(c["veto"].values()) for c in d["cells"]) + d["metrics"]["count"] == np.count_nonzero(expected)
        assert all(sum(c["first"].values()) <= sum(c["overlap"].values()) for c in d["cells"])


def test_reference_original_and_new_launcher_select_same_untouched_fixtures():
    from quant_terminal.discovery.diagnosis import engine
    from quant_terminal.discovery.multi import calibration, campaign, contract, synthetic
    from quant_terminal.discovery.workers import initialize
    initialize()
    spec = contract.experiment(dict(source="synthetic", seed=3050100, scenario="both"), "test")
    prices = campaign.Prices({}, synthetic.frames(spec))
    for fold in range(3):
        cut = prices.prefix(contract.windows("demo", fold)[-1][0]).frames
        before, d = calibration._select(composer.Panel(cut), spec, fold, Counter())
        result = engine.select(cut, "demo", fold, "0.31.0", 3050100, (12, 8))
        assert before["primary"] == (result["chosen"] or {}).get("rule")
        assert result["stats"]["proposed"] == d["proposals"]


def test_blind_comparison_separates_coverage_injection_and_truth():
    from quant_terminal.discovery.diagnosis.experiment import paired
    from quant_terminal.discovery.workers import initialize
    initialize()
    row = paired("both", 3200001, 30401, "development")
    old, new = row["engines"]["0.31.0"], row["engines"]["0.32.0"]
    assert old["done"] == new["done"] == 60
    assert row["control"]["oracle"]["profitable"] and row["control"]["causal"]["viable"]
    assert old["matches"] == 0 and not old["success"] and old["injected"]["success"]
    assert new["matches"] >= 3
    assert all(f["loss"] == "propuesta" for f in old["folds"])
    assert all(f["trace"]["cells"] for f in new["folds"])
    assert row["control"]["planted"] > 0


def test_noise_winner_cannot_pass_after_signal_expires():
    from quant_terminal.discovery.diagnosis.experiment import paired
    row = paired("decay", 3200008, 30401, "development", versions=("0.32.0",))
    new = row["engines"]["0.32.0"]
    assert new["folds"][0]["choice"] and not new["success"]
    assert not row["control"]["causal"]["viable"]


def test_synthetic_hidden_oracle_is_never_a_recovery():
    from quant_terminal.discovery.diagnosis.experiment import paired
    row = paired("hidden", 3200003, 30407, "development", versions=("0.32.0",))
    assert row["control"]["oracle"]["profitable"]
    assert row["control"]["causal"] is None and row["engines"]["0.32.0"]["injected"] is None
    assert not row["engines"]["0.32.0"]["success"]


def test_traces_identify_coincident_signals_and_distinct_margin_without_looking_at_pnl():
    from quant_terminal.discovery.diagnosis.trace import explain
    from quant_terminal.discovery.diagnosis.panels import generate
    frames, truth = generate("both", 3200002, "development")
    panel = composer.Panel(frames)
    a, b = [explain(panel, composer.compose(truth.rule, profile=profile), (936,1128), "demo")
            for profile in ("flat1","flat2")]
    assert a["hashes"]["rule"] != b["hashes"]["rule"]
    for key in ("signals","accepted","exposure","pnl"):
        assert a["hashes"][key] == b["hashes"][key]
    assert a["metrics"]["max_margin"] == 2*b["metrics"]["max_margin"]


def test_interior_attempts_count_conditional_stages_and_sort_ties():
    from quant_terminal.discovery.diagnosis.experiment import _counts
    rows = [dict(ordinal=i, reasons=r, eligible=not r, rule=composer.baseline(), veto={},
                 metrics={"count":1}, funnel={}, score=10.) for i, r in enumerate(
                 ([], ["actividad", "días"], ["actividad", "concentración"], []))]
    totals = _counts(rows)
    assert totals["first"] == {"actividad": 2}
    assert totals["overlap"] == {"actividad": 2, "días": 1, "concentración": 1}
    assert search.selected(rows[::-1])["ordinal"] == 0


def test_near_signal_overlap_is_signed_and_empty_is_not_equivalence():
    from quant_terminal.discovery.diagnosis.experiment import agreement
    assert agreement(np.zeros(2), np.zeros(2)) is None
    assert agreement(np.array([1,-1,0]), np.array([1,1,0])) == .5
    assert agreement(np.array([1,-1,0]), np.array([1,0,1])) == pytest.approx(1/3)


def test_interaction_is_uninformative_by_factor_and_informative_jointly():
    from quant_terminal.discovery.diagnosis.panels import generate
    data, key = generate("interaction", 3200005, "development")
    panel = composer.Panel(data)
    x = panel.x[60]
    flow = composer._setup(x, data[60]["close"], "flow")
    z = x["relative"] >= 1.2
    m = (flow != 0) & (np.arange(len(flow))[:,None] > 168)
    y = key.direction[m]
    assert abs(float((y*flow[m]).mean())) < .1
    assert abs(float((y*(2*z[m]-1)).mean())) < .1
    assert np.all(y == flow[m]*(2*z[m]-1))
    assert key.rule["confirm"] == ["volume"]


def test_redundant_filter_cannot_displace_the_simpler_identical_policy():
    from quant_terminal.discovery.diagnosis.panels import generate
    frames, truth = generate("redundant", 3200017, "development")
    panel = composer.Panel(frames)
    simple = truth.rule
    costly = composer.compose(simple, confirm=["volume"])
    rows = [search.internal(panel, {"design":"demo"}, 0, rule, Counter()) | dict(ordinal=i)
            for i,rule in enumerate((costly,simple))]
    assert rows[0]["signature"] == rows[1]["signature"]
    assert rows[1]["score"]-rows[0]["score"] == pytest.approx(.1)
    assert search.selected(rows)["rule"] == simple


def test_cutoff_and_resumed_batches_cannot_change_scientific_rows():
    from quant_terminal.discovery.diagnosis import engine
    from quant_terminal.discovery.diagnosis.panels import generate
    from quant_terminal.discovery.multi.campaign import Prices
    frames, _ = generate("both", 3200001, "development")
    prefix = Prices({}, frames).prefix(936).frames
    stored = {}
    def record(i, batch, rows):
        if rows is not None:
            stored[i] = rows
        return stored.get(i)
    args = (prefix, "demo", 0, "0.32.0", 30401, (12,8))
    fresh = engine.select(*args, checkpoint=record)
    del stored[1]
    redo = engine.select(*args, checkpoint=record)
    for name in ("chosen","trials","batches"):
        assert redo[name] == fresh[name]
    stored[0] = stored[0][::-1]
    with pytest.raises(ValueError, match="lote"):
        engine.select(*args, checkpoint=record)


def test_saved_batches_preserve_scientific_statistics_even_with_cold_cache():
    from quant_terminal.discovery.diagnosis import engine
    from quant_terminal.discovery.diagnosis.panels import generate
    from quant_terminal.discovery.multi.campaign import Prices
    frames, _ = generate("both", 3200001, "development")
    stored = {}
    def cache(i, record, rows):
        if rows is not None:
            stored[i] = rows
        return stored.get(i)
    args = (Prices({}, frames).prefix(936).frames, "demo", 0, "0.31.0", 30401, (12,8))
    a = engine.select(*args, checkpoint=cache)
    b = engine.select(*args, checkpoint=cache)
    assert a["stats"] == b["stats"]
    assert a["stats"]["simulations"] == sum(r["windows"]*2 for r in a["trials"])
    assert a["telemetry"]["fits"] and not b["telemetry"].get("fits")


def test_gap_is_a_jump_at_open_not_only_a_move_within_a_bar():
    from quant_terminal.discovery.diagnosis.panels import generate
    f = generate("gap", 3200002, "development")[0][60]
    np.testing.assert_allclose(f["open"][200], f["close"][199]*.85)
    np.testing.assert_allclose(f["mark_open"][200], f["mark_close"][199]*.85)


def test_truth_counts_valid_opportunities_and_first_available_utc_per_side():
    from quant_terminal.discovery.diagnosis.experiment import planted
    from quant_terminal.discovery.adaptive.contract import first
    signals = np.zeros((192,5))
    signals[[0,1,155,156],0] = [1,1,-1,-1]
    signals[1,3] = 1
    cells = planted(signals, "demo", 936)
    assert [r["count"] for r in cells] == [2,1,1]
    assert cells[1]["direction"] == "Short"
    assert cells[0]["asset"] == "BTC" and cells[2]["asset"] == "AVAX"
    assert cells[0]["available"] == int(first("demo").timestamp())+937*3600


@pytest.mark.parametrize("column", ["volume","buy","quote"])
def test_negative_turnover_invalidates_synthetic_panel(column):
    from quant_terminal.discovery.diagnosis import engine
    from quant_terminal.discovery.diagnosis.panels import generate
    f = generate("iid", 3200010, "verification")[0]
    f[60][column][800,0] = -1
    with pytest.raises(ValueError):
        engine.validate(f,1512)


def test_null_friction_does_not_give_short_a_fixed_funding_subsidy():
    from quant_terminal.discovery.diagnosis.panels import generate
    frames, key = generate("friction",3210010,"verification")
    payments = frames[60]["funding"][::8]
    assert sorted(np.unique(payments)) == [-.002,.002]
    assert key.rule is None and not key.direction.any()
