from collections import Counter

import numpy as np
import pytest

from quant_terminal.discovery.adaptive import contract as c, panel, search as s
from quant_terminal.discovery.workers import initialize
from quant_terminal.discovery.config import digest


def config(**opts):
    return c.experiment({"source":"fictitious","seed":28982,**opts})


@pytest.fixture(scope="module")
def sample():
    initialize()
    return panel.assemble(config(),panel.synthetic(config()))


def fake(rule,score=1.,fold=0):
    return dict(fold=fold,stage="internal",rule=rule,eligible=score>0,pruned=False,periods=3,score=score)


def test_unique_grammar_and_minimum_per_stratum():
    full = config(design="mirror")
    assert len({digest(r) for r in s.GRID}) == len(s.GRID) == 5600
    proposals = s.propose(full,0,[])
    assert [r["ordinal"] for r in proposals] == list(range(1,81))
    strata = Counter((r["family"],r["step"]) for r in proposals)
    assert len(strata)==10 and set(strata.values())=={8}
    for family,step in strata:
        assert len({(r["model"],r["level"]) for r in proposals if (r["family"],r["step"])==(family,step)})==7
    for r in s.GRID:
        assert r["horizon"] in ([2,4,8] if r["step"]==1 else [12,24])


def test_batches_only_depend_on_earlier_interiors_not_arrival_order():
    spec = config(design="mirror")
    rows = []
    for expected in (80,40,40,40,40):
        proposal = s.propose(spec,0,rows)
        assert len(proposal)==expected
        assert proposal == s.propose(spec,0,rows[::-1])
        rows.extend(fake(rule,float(rule["ordinal"])) for rule in proposal)
    assert len({r["rule"]["number"] for r in rows}) == 240
    assert s.select(spec,0,rows)["ordinal"] == 240
    assert s.select(spec,0,rows[::-1]) == s.select(spec,0,rows)
    assert s.propose(spec,0,rows[:80]) != s.propose(spec,0,[fake(r["rule"],81-r["score"]) for r in rows[:80]])
    for invalid in (rows[:-1],rows[1:]+[rows[1]],rows[:-1]+[rows[-1]|{"stage":"external"}],
                    rows[:-1]+[rows[-1]|{"periods":2}],rows[:-1]+[rows[-1]|{"score":float("nan")}]):
        with pytest.raises(ValueError):
            s.select(spec,0,invalid)


@pytest.mark.parametrize("bad", [{"threshold":True},{"threshold":1},{"family":"import"},{"model":"raw"},
                                  {"risk_bp":100},{"level":-1},{"columns":[]},{"horizon":1},{"number":0}])
def test_strict_types_and_no_mutated_models(bad):
    with pytest.raises(ValueError):
        s.validate_rule(s.propose(config(),0,[])[0]|bad)


def test_no_incomplete_score_or_lucky_exterior_in_adaptation():
    batch = s.propose(config(),0,[])
    for changed in ({"stage":"external"}, {"fold":1}, {"score":None}, {"pruned":True}):
        with pytest.raises(ValueError):
            s.propose(config(),0,[fake(batch[0])|changed]+[fake(r) for r in batch[1:]])
    rows = [fake(r,-1) for r in batch]
    for _ in range(2):
        rows.extend([fake(r,-1) for r in s.propose(config(),0,rows)])
    assert s.select(config(),0,rows) is None
    rows[0].update(rule=rows[0]["rule"]|{"number":False})
    with pytest.raises(ValueError):
        s.select(config(),0,rows)


@pytest.mark.parametrize("model",["rule","ridge","boost","hist"])
def test_fit_and_predictions_use_only_training_and_closed_features(sample,model):
    rule = next(r for r in s.GRID if r["model"]==model and r["family"]=="context" and r["step"]==4)
    start,stop = c.windows("demo",0)[0]
    pred,info = s.forecast(sample,rule,start,stop)
    idx = panel.origins(96,start,4)
    assert info["samples"] == len(idx)*5 and info["last_exit"] < start
    x = sample.x[4,rule["lookback"]]
    expected = np.percentile(x["rms"][idx//4],75)
    assert info["rms_limit"] == pytest.approx(expected)
    if model!="rule":
        assert info["mean"][0] == pytest.approx(x["trend"][idx//4].mean())
    changed = sample.prefix(stop)
    for col in changed.x[4,rule["lookback"]].values():
        col[(start+80)//4:] *= -7
    changed.opens[start:] *= 12
    newpred,newinfo = s.forecast(changed,rule,start,stop)
    assert newinfo == info
    np.testing.assert_array_equal(pred[:20],newpred[:20])


def test_exterior_mutation_cannot_change_interior_selection_inputs(sample):
    end = c.windows("demo",0)[-1][0]
    short = sample.prefix(end)
    modified = sample.prefix(len(sample.opens))
    modified.opens[end:] *= 500
    for (step,w),cols in modified.x.items():
        for col in cols.values():
            col[end//step:] *= -1
    def choice(data):
        controls = [s.control_metrics(s.benchmarks(data,b)) for b in c.windows("demo",0)[:-1]]
        rows = []
        for size in c.batches(config()):
            proposals = s.propose(config(),0,rows)
            assert len(proposals)==size
            for rule in proposals:
                result = s.internal(data,0,rule,controls)
                detail = result.pop("windows")
                rows.append(result|{"windows_sha":digest(detail)})
        return rows,s.select(config(),0,rows),controls

    rows,selected,metrics = choice(short)
    repeated,again,checks = choice(modified.prefix(end))
    assert len(rows)==40 and selected is not None
    assert digest(rows)==digest(repeated) and selected==again and metrics==checks
    with pytest.raises(ValueError):
        s.external(short,0,selected,metrics[0])


def test_pruning_and_score_breakdown(sample):
    bounds = c.windows("demo",0)[:-1]
    p = sample.prefix(bounds[-1][1])
    controls = [s.control_metrics(s.benchmarks(p,b)) for b in bounds]
    rules = s.propose(config(),0,[])
    rows = [s.internal(p,0,rule,controls) for rule in rules]
    assert any(r["pruned"] for r in rows) and any(not r["pruned"] for r in rows)
    for row in rows:
        if row["pruned"]:
            assert row["score"] is None and row["periods"]==1 and not row["eligible"]
        else:
            assert row["periods"]==3
            assert sum(row["components"].values()) == pytest.approx(row["score"])
    r = max((r for r in rows if not r["pruned"]),key=lambda r:r["score"])
    assert r["metrics"]["count"] == sum(len(w["trades"]) for w in r["windows"])
    assert r["simulations"]==6


def test_cash_comparators_and_uncertainty_are_separate(sample):
    end = c.windows("demo",0)[-1]
    p = sample.prefix(end[-1])
    controls = s.benchmarks(p,end)
    assert set(controls) == {"cash","reference","passive"}
    outside = s.external(p,0,None,s.control_metrics(controls))
    w = outside["windows"][0]
    assert w["metrics"]["net_usdt"]=="0" and w["funded"]["state"]=="pending"
    assert w["intervals"]["net"] == [0,0]
    assert outside["fits"]==0 and outside["simulations"]==4
    assert not outside["eligible"] and w["forecast"] is None
    assert s.decision([outside])["outcome"]=="incomplete"


def test_completed_period_is_durable_and_must_match_when_retried(sample,tmp_path):
    from quant_terminal.discovery.adaptive import campaign as run
    from quant_terminal.discovery.journal import Journal
    spec = config()
    end = c.windows("demo",0)[-1][0]
    cut = sample.prefix(end)
    log = Journal.create(tmp_path,dict(config=spec,budget=dict(storage=32)))
    plan = run.plan(log)
    for ref in next(plan):
        run.dispatch(log,ref,{},"first")
        run.commit(log,ref,run.evaluate(cut,ref),{},compact=True)
    job = next(plan)[0]
    run.dispatch(log,job,{},"first")
    class CutPower(Exception):
        pass
    def save(part):
        run.observe(log,job,part,{},"first")
        raise CutPower()
    with pytest.raises(CutPower):
        run.evaluate(cut,job,save)
    recovered = Journal.load(tmp_path,log.id,verify=True)
    last = recovered.events[-1]
    assert last["kind"]=="observed" and last["part"]["period"]==0
    assert job["key"] not in recovered.slots
    assert next(run.plan(recovered))[0]==job
    run.dispatch(recovered,job,{},"second")
    with pytest.raises(ValueError,match="observación"):
        run.observe(recovered,job,last["part"]|{"metrics":{}},{},"second")
    result = run.evaluate(cut,job,lambda item:run.observe(recovered,job,item,{},"second"))
    assert result==run.evaluate(cut,job)
    assert any(e["kind"]=="rechecked" for e in recovered.events)
    run.commit(recovered,job,result,{},panel=cut)
    assert recovered.slots[job["key"]]["row"]["periods"]==len(result["windows"])
