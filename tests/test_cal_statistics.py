"""La prueba estadística usa solo tablas de conteos construidas a mano."""
from copy import deepcopy
from math import isclose

import pytest


def test_registered_sizes_and_simultaneous_exact_limits():
    from quant_terminal.discovery.diagnosis import statistics as s
    assert s.minimum(0.8) == 34
    assert s.minimum(0.95) == 144
    assert s.bounds(0, 0) is None
    assert s.bounds(34,34)[0] > .8 > s.bounds(33,33)[0]
    assert s.bounds(0,144)[1] < .05 < s.bounds(0,143)[1]
    assert s.bounds(178,200)[0] > .8 > s.bounds(177,200)[0]
    assert s.bounds(1,200)[1] < .05 < s.bounds(2,200)[1]
    assert isclose(s.rate(0,34)["ci"][1], 1-.025**(1/34))
    for k, n in ((5,4),(-1,10),(True,1),(0,-1)):
        with pytest.raises(ValueError):
            s.rate(k,n)


def test_presets_are_immutable_separate_and_equal_cost_for_each_pair():
    from quant_terminal.discovery.diagnosis import contract as c
    from quant_terminal.discovery.diagnosis.panels import CASES
    assert c.read_recipe()["id"] == "CAL-032"
    tests, pilot, night = [c.jobs(p) for p in ("test","pilot","night")]
    assert (len(tests),len(pilot),len(night)) == (3,354,2017)
    assert set(r["case"] for r in pilot) == set(CASES)
    assert len(set(r["market"] for r in tests+pilot+night)) == len(tests+pilot+night)-2
    assert not set(r["market"] for r in tests+pilot+night) & set(r["research"] for r in tests+pilot+night)
    ladder = [r for r in night if r["tier"] != "reduced"]
    assert [3*sum(c.sizes(r["tier"])) for r in ladder] == [60,180,101100]
    assert len({(r["market"],r["research"],r["case"]) for r in ladder}) == 1
    assert c.sizes("full") == [400]+[100]*333
    assert c.jobs("night") == night
    assert all(c.experiment({},p)["source"] == "cal032" for p in ("test","night","pilot"))
    for cfg in ({"seed":1},{"case":"iid"},{"source":"asd05"},{"workers":True},{"workers":3},{"seconds":28801},
                {"quota":0},{"preset":"pilot"}):
        with pytest.raises(ValueError):
            c.experiment(cfg,"night")


def test_resource_projection_preserves_pair_count_and_budget_after_resume():
    from quant_terminal.discovery.diagnosis import contract as c
    hw = dict(logical=12,physical=6,ram=16000,available=12000,free=22000)
    spec = c.experiment({}, "night")
    b = c.limits(hw,spec)
    assert b["seconds"] == 28800 and b["workers"] == 2
    assert b["trials"] == 2*(2014*60+60+180+101100)
    reduced = c.limits(hw | dict(logical=2), spec, scale=b["scale"])
    assert reduced["trials"] == b["trials"] and reduced["workers"] == 1
    for row in (dict(free=8191),dict(available=1000)):
        with pytest.raises(ValueError):
            c.limits(hw | row,spec)


def receipts(preset):
    from quant_terminal.discovery.diagnosis import contract as c
    from quant_terminal.discovery.diagnosis.engine import REFERENCE, VARIANT
    from quant_terminal.discovery.diagnosis.panels import STRONG
    from quant_terminal.discovery.config import digest
    def arm(hit):
        return dict(success=hit, mechanism=hit, candidate=hit, injected=hit, cash=0 if hit else 3)
    rows = []
    for job in c.jobs(preset):
        pos = job["case"] in STRONG
        rows.append(job | dict(oracle=pos, viable=True if pos else None, sha=digest(job),
                               engines={REFERENCE:arm(False),VARIANT:arm(pos)}))
    return rows


def test_small_perfect_pilot_still_cannot_certify_false_alarm_control():
    from quant_terminal.discovery.diagnosis import statistics as s
    out = s.assess("pilot", receipts("pilot"))
    assert out["complete"] and out["primary"]["detection"]
    assert out["primary"]["gain_lower"] > 0
    assert not out["primary"]["false_control"]
    assert not out["relative"] and not out["ready"]
    assert out["status"] == "inconcluso"
    assert out["groups"]["strong"]["new"]["n"] == 170
    assert out["groups"]["null"]["new"]["k"] == 0
    assert out["groups"]["strong"]["paired"]["delta"] == 1


def test_measured_improvement_and_absolute_scope_are_different():
    from quant_terminal.discovery.diagnosis import statistics as s
    from quant_terminal.discovery.diagnosis.engine import VARIANT
    records = receipts("night")
    result = s.assess("night", records)
    assert result["relative"] and result["primary"]["absolute"]
    assert result["status"] == "mejora parcial" and not result["ready"]
    assert result["missing_full"] == 1999
    assert result["by_case"]["long"]["paired"]["wins"] == 200
    assert result["by_case"]["long"]["paired"]["ci"][0] > 0
    for r in records:
        if r["case"] == "iid":
            r["engines"][VARIANT].update(candidate=True, cash=0)
    bad = s.assess("night", records)
    assert not bad["relative"] and not bad["primary"]["absolute"]
    assert not bad["primary"]["stable"] and bad["status"] == "desfavorable"


def test_weak_oracle_is_not_viability_and_a_missing_pair_is_never_a_pass():
    from quant_terminal.discovery.diagnosis import statistics as s
    from quant_terminal.discovery.diagnosis.engine import REFERENCE, VARIANT
    rows = receipts("night")
    for r in rows:
        if r["case"] == "interaction":
            r["viable"] = False
            r["engines"][VARIANT] = deepcopy(r["engines"][REFERENCE])
    result = s.assess("night", rows)
    assert result["by_case"]["interaction"]["viable"]["k"] == 0
    assert not result["primary"]["causal"] and not result["relative"]
    assert result["status"] == "inconcluso"
    incomplete = s.assess("night", rows[:-1])
    assert not incomplete["complete"] and not incomplete["relative"]
    assert not s.assess("test", [])["complete"]


def test_ties_and_regression_are_reported_without_excluding_failure_or_cash():
    from quant_terminal.discovery.diagnosis import statistics as s
    from quant_terminal.discovery.diagnosis.engine import REFERENCE, VARIANT
    rows = receipts("pilot")
    for r in rows:
        if r["case"] == "short":
            r["engines"][REFERENCE], r["engines"][VARIANT] = r["engines"][VARIANT], r["engines"][REFERENCE]
        if r["case"] == "long":
            r["engines"][REFERENCE] = r["engines"][VARIANT].copy()
    out = s.assess("pilot", rows)
    assert out["by_case"]["long"]["paired"]["ties"] == 34
    assert out["by_case"]["short"]["paired"]["losses"] == 34
    assert out["by_case"]["short"]["new"]["k"] == 0
    assert out["by_case"]["short"]["new"]["n"] == 34
    assert out["status"] == "desfavorable" and not out["ready"]


def test_reordered_duplicate_and_forged_members_cannot_enter_fixed_plan():
    from quant_terminal.discovery.diagnosis import statistics as s
    from quant_terminal.discovery.diagnosis.engine import VARIANT
    rows = receipts("test")
    for record in (rows[::-1],rows+rows,[rows[0],rows[0]], [rows[0] | {"market":0}]):
        with pytest.raises(ValueError):
            s.assess("test",record)
    rows[0]["engines"][VARIANT]["cash"] = 2
    with pytest.raises(ValueError):
        s.assess("test",rows)


def test_registered_contract_covers_the_human_protocol_and_working_copy(tmp_path, monkeypatch):
    from hashlib import sha256
    import shutil
    from quant_terminal.discovery.diagnosis import contract as c
    assert c.PROTOCOL == sha256(c.PROTOCOL_PATH.read_bytes()).hexdigest()
    assert c.read_recipe()["comparator_commit"].startswith("50814b72")
    for name in ("recipe.json", *c.RECIPE["files"]):
        shutil.copy(c.HERE/name, tmp_path/name)
    monkeypatch.setattr(c,"HERE",tmp_path)
    (tmp_path/"trace.py").write_text("modificado",encoding="utf8")
    with pytest.raises(ValueError, match="implementación"):
        c.read_recipe()
    monkeypatch.setattr(c,"PROTOCOL_PATH",tmp_path/"trace.py")
    with pytest.raises(ValueError,match="protocolo"):
        c.read_recipe()


def test_hiding_an_invalid_decision_or_a_forged_freeze_cannot_earn_success():
    from quant_terminal.discovery.diagnosis import contract as c, statistics as s
    from quant_terminal.discovery.diagnosis.engine import VARIANT
    from quant_terminal.discovery.diagnosis.experiment import paired
    from quant_terminal.discovery.workers import initialize
    initialize()
    job = c.jobs("test")[0]
    row = paired(job["case"], job["market"], job["research"], "verification")
    rec = s.receipt(job,row)
    assert rec["oracle"] and rec["viable"] and rec["engines"][VARIANT]["done"]==60
    assert s.assess("test",[rec])["ready"] is False
    with pytest.raises(ValueError,match="sell"):
        s.receipt(job,row | {"frozen":"0"*64})
    current = row["engines"][VARIANT]
    current["candidate"] = not current["candidate"]
    with pytest.raises(ValueError, match="exterior"):
        s.receipt(job,row)
