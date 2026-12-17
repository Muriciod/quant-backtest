from copy import deepcopy

import pytest

from research.futures_0280 import DESIGN, trajectory, summary, inspect_path


def test_formal_design_and_repeated_preflight_use_separate_seeds():
    assert len(set(DESIGN)) == 96 and (min(s for _,s in DESIGN), max(s for _,s in DESIGN)) == (2802000,2802011)
    assert ("positive", 27903) not in DESIGN
    study = trajectory("positive", 27903)
    assert study["tally"]["scenarios"] == 240 and 96 <= study["tally"]["fits"] <= 99
    assert study["tally"]["long"] > 0 and study["tally"]["short"] > 0
    assert len(study["trials"]) == 51
    assert inspect_path(study)["choices"] > 0
    broken = deepcopy(study)
    broken["cuts"][1]["chosen"] = 42
    with pytest.raises(ValueError):
        inspect_path(broken)
    assert trajectory("positive", 27903)["trials"] == study["trials"]


def test_synthetic_summary_reports_uncertainty_even_without_candidate():
    a = dict(scenario="partial", seed=1, choices=2, stable=False, any=True, candidate=False, false_partial=True)
    b = a | dict(seed=2, choices=0, any=False, false_partial=False)
    s = summary([a,b])
    assert s["any"]["rate"] == .5 and s["any"]["se"] == pytest.approx(.35355339)
    assert s["candidate"]["ci95"][1] > 0 and s["candidate"]["hits"] == 0
    assert s["false_partial"]["hits"] == 1 and s["cash_cuts"] == 4
    with pytest.raises(ValueError):
        summary([a,a])
    with pytest.raises(ValueError):
        summary([a,b | {"scenario": "iid"}])
