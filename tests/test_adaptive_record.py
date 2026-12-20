import json
from pathlib import Path

import pytest

from research.diagnose_0280 import inspect_rows


def test_predecessor_diagnosis_keeps_overlapping_veto_and_first():
    m = dict(net=0, gross=0, costs=0, funding=0, turnover=0, drawdown=0,
             adverse=0, reference=0, count=0, days=0, max_exposure=0, concentration=None)
    stress = dict(metrics=m, breaches=[])
    row = dict(metrics=m, windows=[dict(**stress, stress=stress)]*2,
               reasons=[[0, "datos", "count"], [0, "datos", "days"], [1, "datos", "count"]],
               rule={"complexity": 1}, score=-0.1)
    stats = inspect_rows([row])
    assert stats["first"] == {"count": 1}
    assert stats["overlapping"] == {"days": 1, "count": 1}
    assert stats["base"]["n"] == 2 and stats["positive_mean"] == 0
    with pytest.raises(ValueError, match="Puntuación"):
        inspect_rows([row | {"score": 0.1}])


def test_record_reserves_control_and_closure_capacity():
    recipe = json.loads(Path("quant_terminal/discovery/adaptive/recipe.json").read_bytes())
    plan = recipe["search"]
    n = sum(plan["batches"]) + len(recipe["comparators"])
    budget = recipe["budget"]
    assert 200 <= n <= 300 and n*3 <= 900
    assert n <= plan["max_proposals"] <= 500
    assert budget["active_s"] == 8*3600
    assert budget["compute_s"] < budget["active_s"]
    assert budget["cpu_s"] <= 24*3600
    assert budget["journal_mib"] < budget["output_mib"] <= 4096
    assert budget["reserve_mib"] >= 8192
