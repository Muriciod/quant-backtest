from math import sqrt

import pytest

from quant_terminal.discovery.adaptive import campaign as engine, contract as c
from quant_terminal.discovery.journal import Journal, Limit
from research import calibrate_0290 as calibration


def test_nonzero_uncertainty_and_bonferroni():
    assert calibration.interval(0,2)["lower"] == 0
    assert .79 < calibration.interval(0,2)["upper"] < .80
    assert calibration.interval(0,2)["mcse"] == pytest.approx(sqrt((.5/3)*(2.5/3)/2))
    assert calibration.interval(0,147)["upper"] <= .05 < calibration.interval(0,146)["upper"]
    assert calibration.interval(2,2)["upper"] == 1
    with pytest.raises(ValueError):
        calibration.interval(1,0)


def test_no_market_or_replacement_seed_in_calibration(tmp_path):
    assert len(calibration.DESIGN) == len(set(calibration.DESIGN)) == 18
    for source,seed in [("history",2903000),("asd03",1),("common",1)]:
        with pytest.raises(ValueError):
            calibration.trajectory(source,seed,tmp_path)
    assert not list(tmp_path.iterdir())


def test_batches_are_committed_before_attempt_and_verified_on_resume(tmp_path):
    spec = c.experiment({"source":"fictitious"})
    log = Journal.create(tmp_path,dict(config=spec,budget={"storage":16}))
    flow = engine.plan(log)
    jobs = next(flow)
    assert len(jobs)==3 and all(j["stage"]=="control" for j in jobs)
    for j in jobs:
        engine.dispatch(log,j,{},"test")
        controls = {k:{s:{"metrics":{"net":0},"curve":[]} for s in ("base","adverse")}
                    for k in ("reference","passive","cash")}
        engine.commit(log,j,controls,{},compact=True)
    batch = next(flow)
    assert len(batch)==20
    first = batch[0]
    engine.dispatch(log,first,{},"test")
    assert log.slots["p0-0"]["seq"] < log.events[-1]["seq"]
    assert log.events[-1]["token"] == "test"
    copy = Journal.load(tmp_path,log.id,verify=True)
    assert next(engine.plan(copy))==batch
    copy.slots["p0-0"]["rules"][0]["level"] = 55
    with pytest.raises(ValueError):
        next(engine.plan(copy))


def test_attempts_never_refresh_across_interruptions(tmp_path):
    spec = c.experiment({"source":"fictitious"})
    log = Journal.create(tmp_path,dict(config=spec,budget={"storage":16}))
    job = next(engine.plan(log))[0]
    log.events.extend([dict(kind="training",fold=0)]*300)
    with pytest.raises(Limit):
        engine.dispatch(log,job,{},"test")


def test_aggregate_verification_rejects_missing_and_unregistered_runs():
    from research.check_0290 import validate
    report = dict(done=0,rows=[],pending=[],failed={},stop="completa",recipe=c.RECIPE_SHA,
                  protocol=c.PROTOCOL,scenarios={})
    with pytest.raises(ValueError):
        validate(report,calibration.DESIGN)
    with pytest.raises(ValueError):
        validate(report|dict(done=1,rows=[dict(name="iid",seed=0)]),[calibration.DIAGNOSTIC])


def test_frozen_synthetic_evidence_for_all_seeds():
    import json
    from pathlib import Path
    from research.check_0290 import validate

    root = Path(__file__).resolve().parents[1]/"results/discovery-0.29.0"
    formal = json.loads((root/"calibration.json").read_bytes())
    demo = json.loads((root/"diagnostic.json").read_bytes())
    validate(formal,calibration.DESIGN)
    validate(demo,[calibration.DIAGNOSTIC])
    assert formal["calibration"]=="inconclusa"
    assert sum(row["evaluated"] for row in formal["rows"])==12960
    assert all(row["candidate"]==(row["name"] in ("positive","negative","partial"))
               and len(row["cuts"])==3 for row in formal["rows"])
    assert sum(row["favorable"] for row in formal["rows"] if row["name"] in
               ("iid","common","tails","volatility","dependence"))==7
    assert not any(row["false_partial"] for row in formal["rows"])
    assert demo["rows"][0]["evaluated"]==120
    for key,limit in [("wall",14400),("cpu",43200),("disk",2*1024**3)]:
        assert 0<demo[key]<demo[key]+formal[key]<limit
