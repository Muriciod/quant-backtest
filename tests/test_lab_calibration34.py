from collections import Counter

import numpy as np
import pytest

from quant_terminal.discovery.config import digest
from quant_terminal.discovery.lab import calibration34 as cal


def test_plan_counts_independent_panels_and_rejects_foreign_indices():
    counts = Counter(cal.case_at(i, "evaluation") for i in range(2008))
    assert sum(counts.values()) * cal.COST == 361440
    assert all(counts[name] == 200 for name in (
        "long", "short", "both", "localized", "interaction", "iid", "dependent", "tails", "volatility", "friction"))
    assert all(counts[name] == 1 for name in (
        "hidden", "redundant", "decay", "weak", "stress", "sequential", "unknown", "spurious"))
    for index, stage in ((True, "development"), (-1, "development"), (0, "history"), (18, "verification"),
                         (2008, "evaluation")):
        with pytest.raises(ValueError):
            cal.case_at(index, stage)


@pytest.mark.parametrize("index", [15, 16, 17])
def test_diagnostic_drift_only_reaches_the_market_at_i_plus_two(index):
    frames, truth = cal.market(index)
    base, initial = cal.panels.generate("both", 3401000 + index, "development")
    active = initial.direction.copy()
    if index == 17:
        active[cal.windows("demo", 0)[-1][0]-6:] = 0
    else:
        prior = np.vstack([np.zeros(5), base[60]["quote"][:-1]])
        active *= np.where(prior > 4e6, 1, 0 if index == 15 else -1)
    assert truth.rule is None
    assert np.array_equal(truth.direction, active)
    at = np.flatnonzero(np.any(active != initial.direction, axis=1))[0]
    assert np.array_equal(frames[60]["close"][:at+2], base[60]["close"][:at+2])
    assert not np.array_equal(frames[60]["close"][at+2], base[60]["close"][at+2])
    assert np.allclose(frames[60]["buy"]/frames[60]["volume"], .5+.3*initial.direction)


def test_specialization_uses_active_interior_parent_or_completes_pair_coverage():
    def row(family, score, active):
        rule = cal.composer.compose(cal.composer.baseline(), family=family)
        return dict(rule=rule, active=active, signature=family, score=score, ordinal=0)

    rows = [row("rsi", 5, False), row("ema", None, True)]
    assert [r["family"] for r in cal.specialists(rows)] == ["breakout", "pullback", "sweep", "fvg", "reversion"]
    rows.extend((row("vwap", 3, True), row("pullback", 1, True)))
    rules = cal.specialists(rows)
    assert {r["asset"] for r in rules} == {"BTC", "ETH", "NEAR", "AVAX", "LINK"}
    assert all(r["family"] == "vwap" and not r["confirm"] for r in rules)


def test_component_increment_uses_only_common_windows_when_one_rule_is_pruned():
    def period(n, net, adverse):
        return dict(bounds=[n, n+1], base=dict(net=net), adverse=dict(net=adverse),
                    info=dict(funnel=dict(selected=1)))

    pair = [period(0, .03, .01), period(1, .05, .03), period(2, .70, .60)]
    anchor = [period(0, .02, -.01), period(1, -.03, -.06)]
    comparison = cal.increment(pair, anchor)
    assert comparison["net"] == pytest.approx(.045)
    assert comparison["adverse"] == pytest.approx(.055)
    assert comparison["windows"] == [3, 2] and comparison["common"] == 2
    with pytest.raises(ValueError):
        cal.increment(pair, anchor[1:])


@pytest.fixture(scope="module")
def interaction():
    sealed = []
    summary, detail = cal.run(4, freeze=sealed.append)
    assert sealed == [summary["seal"]] == [detail["frozen"]]
    assert digest(detail) == summary["sha"]
    return summary, detail


def test_strictly_paired_budgets_and_frozen_mechanism_trace(interaction):
    row, detail = interaction
    assert row["case"] == "interaction" and row["stage"] == "development"
    assert set(row["arms"]) == {"0.32.0", "0.33.0", "0.34.0"}
    assert row["calls"] == 0 and sum(r["trials"] for r in row["arms"].values()) == 180
    for arm, result in row["arms"].items():
        assert result["trials"] == 60 and result["budget12"]["trials"] == 36
        assert result["simulations"] == detail["engines"][arm]["stats"]["simulations"]
        assert result["budget12"]["simulations"] == detail["engines"]["12"]["stats"]["simulations"]
        assert not result["budget12"]["exact"]
        for fold in detail["engines"][arm]["folds"]:
            trials = fold["trials"]
            assert len({digest(r["rule"]) for r in trials}) == 20
            assert all(r["trained_before"] for r in trials)
            assert (fold["choice"] or {}).get("rule") == fold["outer"]["rule"]
            if arm == "0.34.0":
                assert trials[12]["rule"]["family"] == "flow"
                assert trials[12]["rule"]["confirm"] == ["volume"]
                assert fold["matches"] == 1
                comparison = fold["incremental"]["flow"]
                assert comparison["common"] == min(trials[12]["windows"], trials[11]["windows"])
                assert np.isfinite([comparison["net"], comparison["adverse"]]).all()
                assert fold["stages"]["represented"] and fold["stages"]["evaluated"] == 1
    assert row["arms"]["0.34.0"]["budget12"]["loss"] == ["propuesta"]*3


def test_extra_component_metrics_preserve_the_original_033_comparator(interaction):
    _, detail = interaction
    frames, _ = cal.market(4)
    prefix = cal.Prices({}, frames).prefix(cal.windows("demo", 0)[-1][0])
    original = cal.calibration.select(prefix.frames, 0, "0.33.0", 0)
    measured = detail["engines"]["0.33.0"]["folds"][0]
    assert measured["trials"] == original["trials"]
    assert measured["choice"] == original["chosen"]
    assert measured["batches"] == original["batches"]


def test_missing_panels_block_decision_and_receipts_are_not_interchangeable(interaction):
    row, _ = interaction
    verdict = cal.assess([row], "development")
    assert verdict["done"] == 1 and verdict["planned"] == 18 and not verdict["complete"]
    assert verdict["missing"] == [0, 1, 2, 3, *range(5, 18)]
    assert verdict["status"] == "inconcluso" and not verdict["ready"] and not verdict["relative"]
    assert verdict["by_case"]["interaction"]["arms"]["0.34.0"]["exact"]["n"] == 1
    for rows in ([row, row], [row | {"stage": "verification"}], [row | {"index": 7}],
                 [row | {"sha": "0"*64}]):
        with pytest.raises(ValueError):
            cal.assess(rows, "development")


def test_paired_decision_uses_both_references_and_cannot_average_away_harm():
    def trial(success, candidate):
        state = dict(exact=success, functional=success, candidate=candidate, mechanism=success)
        return state | dict(budget12=state)

    hit, miss, false = trial(True, True), trial(False, False), trial(False, True)

    def row(first, second, new, causal=True):
        return dict(causal=causal, arms={"0.32.0": first, "0.33.0": second, "0.34.0": new})

    strong = [row(miss, miss, hit)]*200
    noise = [row(miss, miss, miss, None)]*200
    cases = {name: cal.stratum(name, strong) for name in cal.panels.STRONG}
    cases.update({name: cal.stratum(name, noise) for name in cal.panels.NULLS})
    decision = cal.decision(cases)
    assert decision["primary"]["absolute"] and decision["relative"] and not decision["ready"]
    cases["iid"] = cal.stratum("iid", noise[:198]+[row(false, miss, false, None)]*2)
    assert cases["iid"]["comparisons"]["0.32.0"]["harm"]["k"] == 0
    assert cases["iid"]["comparisons"]["0.33.0"]["harm"]["k"] == 2
    decision = cal.decision(cases)
    assert not decision["primary"]["stable"] and not decision["relative"]
    cases["interaction"] = cal.stratum("interaction", [row(hit, hit, miss)]*200)
    assert cal.decision(cases)["status"] == "desfavorable"


def test_verification_output_cannot_overwrite_a_run_or_enter_one_drive(tmp_path):
    from qa import lab_calibration34

    with pytest.raises(FileExistsError):
        lab_calibration34.create_log(tmp_path, {})
    with pytest.raises(ValueError):
        lab_calibration34.create_log(tmp_path/"OneDrive"/"cal-034", {})
    fresh = tmp_path/"cal-034"
    assert lab_calibration34.create_log(fresh, {}).meta["stage"] == "verification"
    with pytest.raises(FileExistsError):
        lab_calibration34.create_log(fresh, {})


def test_published_pilot_receipts_reconcile_without_opening_a_market():
    import json
    from hashlib import sha256
    from pathlib import Path
    from quant_terminal.discovery.lab import calibration34 as cal
    raw = (Path(__file__).resolve().parents[1]/"results/discovery-0.34.0/calibration.json").read_bytes()
    assert sha256(raw).hexdigest()=="7d6827ec8ed04fcac391b406cada369fb2def24277ecad63c9f4f59c966ea128"
    pilot = json.loads(raw)
    assert pilot["charged"]==18*cal.COST and pilot["status"]=="completed"
    assert all(r["calls"]==0 for r in pilot["runs"])
    assert cal.digest(pilot["aggregate"])==cal.digest(cal.assess(pilot["runs"],"verification"))
    assert not pilot["aggregate"]["ready"] and pilot["aggregate"]["complete"]
    for name, expected in zip(cal.ARMS, [2,2,3], strict=True):
        results = [r["arms"][name] for r in pilot["runs"]]
        assert sum(r["exact"] for r in results[:5])==expected
        assert not any(r["candidate"] for r in results[9:14])
        assert sum(r["budget12"]["exact"] for r in results[:5])==1
