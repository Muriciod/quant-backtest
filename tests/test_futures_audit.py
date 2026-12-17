from copy import deepcopy

import pytest

from quant_terminal.discovery.futures.contract import grid
from quant_terminal.discovery.futures.panel import prepare
from quant_terminal.discovery.futures.search import external, internal
from research.audit_futures_0280 import check_row, recount


@pytest.fixture(scope="module")
def fixture():
    p = prepare(dict(source="perpetual", scenario="positive", seed=27901), None)
    return p, external(p, 1, grid(p.config)[2])


def test_independent_replay_all_controls_delays_and_sides(fixture):
    panel, row = fixture
    totals = check_row(panel, row)
    assert totals["long"] > 0 and totals["short"] > 0 and totals["payments"] > 0
    assert totals["scenarios"] == 8 and totals["fits"] == 1
    assert totals["predictions"] == 372
    assert check_row(panel, external(panel, 0, None))["fits"] == 0


@pytest.mark.parametrize("field", ["entry_fee", "exit_fill", "qty", "funding", "net", "signal", "gross",
                                    "spread", "scale", "decision", "payments", "curve", "frozen", "threshold"])
def test_reject_tampering_with_ledger_without_training_again(fixture, field):
    panel, row = fixture
    copy = deepcopy(row)
    w = copy["windows"][0]
    if field == "payments":
        next(t for t in w["trades"] if t["payments"])["payments"][0]["rate"] = "0.01"
    elif field == "curve":
        w["curve"][15][1] += .0001
    elif field == "frozen":
        w["metrics"]["risk"] = not w["metrics"]["risk"]
    elif field == "threshold":
        copy["rule"]["threshold"] = 99
    else:
        w["trades"][0][field] = "-12"
    with pytest.raises(ValueError):
        check_row(panel, copy)


def test_independent_selection_recomputes_utility_and_activity(fixture):
    panel, _ = fixture
    first = [internal(panel, 0, r) for r in grid(panel.config)]
    assert recount(first) in grid(panel.config)
    first[1]["score"] += .01
    with pytest.raises(ValueError):
        recount(first)
