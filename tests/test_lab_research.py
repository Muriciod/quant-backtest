"""Planificación causal de ASD-07, fuera de los mercados históricos."""
from copy import deepcopy
from itertools import islice

import pytest

from quant_terminal.discovery.config import digest
from quant_terminal.discovery.lab import analytics, mechanisms, plan, research, rules, study


def spec(**kwargs):
    return plan.configure(dict(seconds=600, storage=128, ram=2048, trials=520, models=["rule","ridge"]) | kwargs)


@pytest.mark.parametrize("duration,seconds", [("quick",900),("explore",7200),("deep",28800),("intensive",86400),("custom",5100)])
def test_time_profiles_and_worker_limits(duration,seconds):
    assert spec(duration=duration, seconds=seconds, workers=4)["seconds"] == seconds
    if duration not in ("custom","intensive"):
        with pytest.raises(ValueError):
            spec(duration=duration, seconds=seconds+1)
    with pytest.raises(ValueError):
        spec(workers=5)


def test_history_never_accepts_scalp_or_custom_periods():
    c = spec(source="historical")
    assert research.weights(c) == {"swing":60, "day":40}
    for opts in (dict(steps=[1,60]), dict(styles=["scalp"], steps=[15]), dict(years=[2023,2024]),
                 dict(stage="evaluation"), dict(weights=dict(day=-1,swing=86,scalp=15))):
        with pytest.raises(ValueError):
            spec(source="historical", **opts)
    assert research.weights(spec(styles=["day"], steps=[15])) == {"day":100}
    assert research.weights(spec(styles=["scalp","swing","day"])) == {"swing":45,"day":40,"scalp":15}


def test_initial_breadth_and_disjoint_structural_families():
    c = spec()
    memories = [research.Memory(c) for _ in range(2)]
    history = []
    for _ in range(6):
        one, state = memories[0].batch()
        other, saved = memories[1].batch()
        assert one == other and state == saved
        assert one and all(rules.validate(j["rule"]) for j in one)
        history += [j for j in one if not j["control"]]
    assert {j["rule"]["id"] for j in history[:18]} == set(mechanisms.CATALOG)
    assert {j["rule"]["step"] for j in history} == {15,60,240,1440}
    assert len({plan.key(j) for j in history}) == len(history)
    assert any("not" in str(j["rule"]) for j in history) and any("'or'" in str(j["rule"]) for j in history)
    assert abs(sum(j["rule"]["style"]=="swing" for j in history)/len(history)-.60)<.08


def row(n, **kw):
    return dict(ordinal=n, phase="inner", candidate=True, family="persistence", style="swing",
        score=.001*n, eligible=True, count=50, rate=.02, gross_rate=.03, direction="both",
        stress=.01, signature=str(n), signals=f"signal{n}", active_days=format(1<<n,"x"),
        edge=dict(causes=[]), step=60, reasons=[]) | kw


def test_next_batch_depends_only_on_interior_diagnosis_and_is_recoverable():
    c = spec(steps=[60], styles=["swing"], assets=["BTC","ETH"])
    m, twin = research.Memory(c), research.Memory(c)
    first, state = m.batch()
    twin.restore(state)
    for i,j in enumerate(first,1):
        if not j["control"]:
            r = row(i, family=j["rule"]["id"])
            for x in m, twin:
                x.observe(r,j)
    with pytest.raises(ValueError):
        m.observe(row(100,phase="outer"),first[0])
    second, memo = m.batch()
    assert (second, memo) == twin.batch()
    candidates = [j for j in second if not j["control"]]
    assert any(j["parent"] and j["why"] for j in candidates)
    assert any(not j["parent"] for j in candidates)
    assert not set(map(plan.key,candidates)) & {plan.key(j) for j in first if not j["control"]}


@pytest.mark.parametrize("causes", (["A"],["B"],["D"],["E"],["G"]))
def test_each_diagnosis_has_a_distinct_first_contrast(causes):
    c = spec()
    j = mechanisms.anchor(c,"persistence","swing",60)
    variations = list(research.mutations(c,j,row(1,edge={"causes":causes})))
    assert variations and variations[0]["why"].startswith(causes[0]+" · ")
    assert any(r["model"]=="ridge" for r in variations)
    assert all(item["parent"]==plan.key(j) and rules.validate(item["rule"]) for item in variations)


def test_no_cosmetic_fill_when_stagnant_or_specific():
    m = research.Memory(spec())
    for _ in range(36):
        if not m.stagnant:
            m.batch()
            m.complete()
    assert m.stagnant and m.dry==32
    assert not m.batch()[0]
    r = mechanisms.anchor(spec(),"recovery","day",60)["rule"]
    own = research.Memory(spec(rules=[r], specific=True))
    first, state = own.batch()
    assert len([j for j in first if not j["control"]]) == 1
    assert own.batch()[0] == []
    clone = research.Memory(own.c)
    clone.restore(state)
    assert clone.batch()[0] == []


def test_freeze_rejects_shared_signals_high_overlap_and_duplicate_mechanism():
    rows = [row(1),row(2,family="recovery"),row(3,family="residual"),row(4,signals="signal3"),
            row(5,family="recovery",active_days="ff"), row(6,family="personal",active_days="fe")]
    assert analytics.freeze(rows) == [6,4,2]
    rows.append(row(7, phase="outer"))
    assert analytics.freeze(list(reversed(rows))) == [6,4,2]


def test_qualification_requires_both_sensitivities_and_incremental_model_gain():
    c = spec()
    job = mechanisms.anchor(c,"persistence","swing",60) | dict(model="ridge")
    base = row(1, identity=plan.key(job))
    jobs = {1:job}
    checks = list(research.sensitivity(job))
    assert len(checks) == 2 and all(j["control"] for j in checks)
    alt = next(j for j in mechanisms.controls(job) if j["control"]=="sin modelo")
    comparisons = [row(i,identity=plan.key(v),candidate=False,rate=-.02) for i,v in enumerate([alt,*checks],2)]
    assert "falta contraste" in research.qualify([base],jobs)[0]["reasons"]
    failed = research.qualify([base,*comparisons],jobs)[0]
    assert "sensibilidad insuficiente" in failed["reasons"] and "F" in failed["edge"]["causes"]
    comparisons[1]["rate"] = .01
    assert research.qualify([base,*comparisons],jobs)[0]["eligible"]
    comparisons[0]["rate"] = .03
    assert "sin mejora frente a la regla" in research.qualify([base,*comparisons],jobs)[0]["reasons"]
    assert not base["reasons"] and base["eligible"]


def test_batch_state_resumes_without_reusing_main_and_blocks_proposals_after_freeze(tmp_path):
    c = spec(steps=[60], styles=["day"], assets=["BTC"], ram=1024)
    log = study.create(tmp_path,c)
    r = study.Study(log,lambda:"",lambda _:None)
    jobs, state = r.memory.batch()
    r.propose(jobs,agenda=state)
    new = study.Study(study.load(tmp_path,log.id),lambda:"",lambda _:None)
    assert new.memory.pending and new.memory.index == 1
    assert new.pending == r.pending and new.memory.fresh == r.memory.fresh
    for obj in (r,new):
        obj.memory.complete()
    assert r.memory.batch() == new.memory.batch()
    r.event("freezing", key="selection",selected=[],seal=digest([c,[]]))
    with pytest.raises(ValueError,match="cerrada"):
        r.propose([jobs[0]])


def test_calibration_skips_charges_without_a_result_even_after_restart(tmp_path):
    c = spec(source="calibration",trials=180,ram=1024)
    log = study.create(tmp_path,c)
    log.append("charge", size=180, ordinal=0, stage="calibration")
    runner = study.Study(study.load(tmp_path,log.id),lambda:"",lambda _:None)
    with pytest.raises(study.Limit):
        runner.calibrate()
    assert len([e for e in runner.log.events if e["kind"] == "charge"])==1


def test_old_diary_can_be_verified_but_cannot_run(tmp_path):
    config = spec()
    for name in ("weights","stage","duration"):
        config.pop(name)
    log = study.Journal.create(tmp_path,dict(config=config,version="0.33.0",revision=2,
        protocol="eedd650",budget=dict(storage=config["storage"]),signature=digest(config)))
    log.append("paused")
    saved = study.load(tmp_path,log.id,True)
    assert study.archived(saved)
    with pytest.raises(study.Incompatible):
        study.Study(saved,lambda:"",lambda _:None).run()
    assert study.load(tmp_path,log.id,True).head == saved.head


def test_same_24_hour_execution_and_passive_reference_have_one_charge():
    c = spec()
    anchor = mechanisms.anchor(c,"persistence","swing",60)
    r = anchor["rule"] | {"hold":24}
    day = anchor | {"rule":r | dict(style="day")}
    swing = anchor | {"rule":r}
    assert plan.key(day) == plan.key(swing)
    assert plan.key(day) != plan.key(anchor)
    pullback = research._structure(anchor,"mecanismo")
    def passive(j):
        return next(v for v in mechanisms.controls(j) if v["variant"]=="passive")
    assert plan.key(passive(anchor)) == plan.key(passive(pullback))
    assert plan.key(passive(anchor)) != plan.key(passive(anchor | dict(profile=anchor["profile"] | dict(leverage=3))))


@pytest.mark.parametrize("options", [dict(source="historical"),dict(source="calibration",stage="evaluation")])
def test_study_requires_exe_before_creating_reserved_diary(tmp_path, monkeypatch, options):
    monkeypatch.setattr(study,"preflight",lambda *args: pytest.fail("no se debe tocar el inventario"))
    with pytest.raises(ValueError,match="EXE"):
        study.create(tmp_path,spec(**options))
    assert not list(tmp_path.iterdir())


def test_first_groups_include_models_specialists_and_multiday_horizons():
    c = plan.configure({})
    memory = research.Memory(c)
    proposals = []
    for _ in range(15):
        batch, _ = memory.batch()
        for j in batch:
            if not j["control"]:
                proposals.append(j)
                rule = j["rule"]
                memory.observe(row(len(proposals),family=rule["id"],style=rule["style"],step=rule["step"]),j)
        memory.complete()
    assert {j["model"] for j in proposals}==set(c["models"])
    assert {j["rule"]["hold"]*j["rule"]["step"]//1440 for j in proposals
            if j["rule"]["style"]=="swing"}=={1,2,3,5,7}
    assert any(len(j["rule"]["assets"])==1 and j["rule"]["direction"]!="both" for j in proposals)
    assert any(j["regime"]=="changed" for j in proposals)
    assert any(j["parent"] for j in proposals)


def test_dual_role_parent_can_generate_competing_descendants():
    c=spec()
    parent = mechanisms.anchor(c,"recovery","day",60) | dict(control="coincide")
    varied = list(research.mutations(c,parent,row(1,family="recovery")))
    assert varied and all(not j["control"] for j in varied)
