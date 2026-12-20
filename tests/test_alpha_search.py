"""ASD-04, controles reproducibles únicamente con series ficticias."""
from collections import Counter
from copy import deepcopy
from math import sqrt

import numpy as np
import pytest

from quant_terminal.discovery.adaptive import contract, panel
from quant_terminal.discovery.alpha import search as s
from quant_terminal.discovery.config import digest
from quant_terminal.discovery.workers import initialize

CONFIG = contract.experiment(dict(source="fictitious", seed=30173))


def window(net, adverse=None, reference=-.20, dd=.001):
    m = dict(net=net, adverse=net if adverse is None else adverse, reference=reference, gross=net,
             drawdown=dd, drawdown_capital=dd, risk=False, max_exposure=.4, count=10, days=5)
    return dict(metrics=m, stress={"metrics":m|{"net":m["adverse"]}}, trades=[
        dict(exit=i*86400, net="1") for i in range(10)])


def test_absolute_gate_and_pooled_pnl_even_if_reference_crashes():
    loss = s.score([window(-.001)]*3, 5)
    assert not loss["eligible"] and loss["score"] == pytest.approx(-13)
    assert not s.score([window(.01,-.001)]*3, 5)["eligible"]
    constant = s.score([window(.01)]*3, 5)
    assert constant["eligible"] and constant["score"] == pytest.approx(97)
    assert constant == s.score([window(.01, reference=.7)]*3, 5)
    assert not s.score([window(.01)]*2, 1)["eligible"]
    varying = s.score([window(.01), window(.02), window(.03)], 10)
    assert varying["score"] == pytest.approx(200-2.5-.5*sqrt(20000/3)-1)
    assert varying["score"] == pytest.approx(sum(varying["components"].values()))
    assert not s.score([window(.01,dd=.08)]*3,1)["eligible"]


def test_concentration_or_no_denominator_and_adverse_activity():
    a = [window(.01) for _ in range(3)]
    a[0]["trades"][0]["net"] = "68"
    r = s.score(a,3)
    assert not r["eligible"] and r["concentration"] == pytest.approx(70/97)
    for w in a:
        w["trades"] = []
    assert s.score(a,3)["concentration"] is None
    assert not s.score(a,3)["eligible"]
    a = [window(.01) for _ in range(3)]
    a[2]["stress"]["metrics"]["days"] = 2
    assert not s.score(a,3)["eligible"]
    with pytest.raises(ValueError):
        s.score([window(float("nan"))]*3,3)


def test_share_activity_consistency_and_drawdown_limits_are_separate():
    a = [window(.01) for _ in range(3)]
    for i in range(8):
        a[0]["trades"][i].update(net="10",exit=0)
    result = s.score(a,1)
    assert result["concentration"]==pytest.approx(30/102)
    assert result["day_share"]==pytest.approx(80/102)
    assert {r[2] for r in result["reasons"]}=={"dependency"}
    a = [window(.01) for _ in range(3)]
    a[0]["stress"]["metrics"].update(drawdown_capital=.05)
    assert s.score(a,1)["components"]["drawdown"]==-125
    for w in a:
        w["metrics"].update(count=9, days=3)
    assert {r[2] for r in s.score(a,1)["reasons"]}=={"pooled_count","pooled_days","score"}
    b = [window(.05),window(-.0001),window(-.0001)]
    assert "consistency" in [r[2] for r in s.score(b,1)["reasons"]]


def fake(rule, score=1.):
    return dict(rule=rule, stage="internal", fold=0, periods=3, pruned=False, eligible=score>0,
                score=score, signature=str(rule["ordinal"]), similarity=str(rule["ordinal"]))


def test_strata_unique_proposals_and_full_selection_only():
    assert s.SIZE == sum(s.catalog().values()) == 50400
    assert len({digest({k:v for k,v in r.items() if k!="number"}) for r in s.GRID}) == s.SIZE
    first = s.propose(CONFIG,0,[],140)
    counts = Counter((r["family"],r["step"],r["model"],r["level"]) for r in first)
    assert len(counts)==70 and set(counts.values())=={2}
    rows = [fake(r, r["number"]) for r in first]
    next_batch = s.propose(CONFIG,0,rows,100)
    assert next_batch == s.propose(CONFIG,0,rows[::-1],100)
    assert next_batch != s.propose(CONFIG,0,[r|{"score":1/r["score"]} for r in rows],100)
    assert len({r["number"] for r in first+next_batch})==240
    assert s.select(CONFIG,0,rows,140) == max(first,key=lambda r:r["number"])
    assert s.select(CONFIG,0,[fake(r,-1) for r in first],140) is None
    for invalid in (rows[1:], rows[:-1]+rows[:1], rows[:-1]+[rows[-1]|{"stage":"external"}]):
        with pytest.raises(ValueError):
            s.select(CONFIG,0,invalid,140)
    with pytest.raises(ValueError):
        s.propose(CONFIG,0,rows,40001-len(rows))
    for bad in (dict(context="future"),dict(risk_bp=25),dict(step=True)):
        with pytest.raises(ValueError):
            s.validate_rule(first[0]|bad)


def test_tie_breaks_by_complexity_then_ordinal_and_never_by_reference():
    left = s.GRID[36]|{"ordinal":1}
    right = s.GRID[0]|{"ordinal":2}
    assert left["complexity"] == right["complexity"]
    rows = [fake(right),fake(left)]
    assert s.select(CONFIG,0,rows,2)==left
    rows[1] = fake(s.GRID[1]|{"ordinal":1})
    assert s.select(CONFIG,0,rows,2)==right
    with pytest.raises(ValueError):
        s.select(CONFIG,0,[rows[0],rows[1]|{"periods":1,"pruned":True}],2)


@pytest.fixture(scope="module")
def sample():
    initialize()
    return panel.assemble(CONFIG,panel.synthetic(CONFIG))


def test_mutation_cannot_change_features_orders_or_selection(sample):
    bounds = contract.windows("demo",0)
    end = bounds[-1][0]
    a = sample.prefix(end)
    b = sample.prefix(len(sample.opens))
    b.opens[end:] *= 10
    for (step,_), x in b.x.items():
        for values in x.values():
            values[end//step:] *= -10
    controls = [s.control_metrics(s.benchmarks(a,w)) for w in bounds[:-1]]
    picks = s.propose(CONFIG,0,[],4)
    rows = [s.internal(a,0,r,controls) for r in picks]
    repeated = [s.internal(b.prefix(end),0,r,controls,detail=True) for r in picks]
    for row, detail in zip(rows,repeated):
        assert row["windows_sha"] == digest(detail.pop("windows"))
        assert row == detail
    assert s.select(CONFIG,0,rows,4)==s.select(CONFIG,0,repeated,4)
    with pytest.raises(ValueError):
        s.internal(b,0,picks[0],controls)


def test_training_thresholds_cache_and_unknown_context(sample):
    start,stop = contract.windows("demo",0)[0]
    rule = next(r for r in s.GRID if r["family"]=="context" and r["model"]=="ridge" and
                r["step"]==4 and r["context"]=="market" and r["side"]=="short")
    p = sample.prefix(stop)
    pred, fit = s.forecast(p,rule,start,stop)
    assert fit["last_exit"] < start and np.all(pred<=0)
    stats = s.cache_stats()
    s.forecast(p,rule|{"threshold":20},start,stop)
    assert s.cache_stats()["hits"] > stats["hits"]
    q = sample.prefix(stop)
    q.opens[start:] *= .4
    q.x[4,rule["lookback"]]["context"][(start+80)//4:] *= -5
    other, refit = s.forecast(q,rule,start,stop)
    assert fit == refit
    np.testing.assert_array_equal(pred[:20],other[:20])
    assert s.cache_stats()["fits"] > stats["fits"]
    invalid = sample.prefix(stop)
    invalid.x[4,rule["lookback"]]["rms"][start//4] = 0
    assert (s.forecast(invalid,rule,start,stop)[0][0]==0).all()


def test_external_ablation_cash_and_audit(sample):
    bounds = contract.windows("demo",0)[-1]
    p = sample.prefix(bounds[-1])
    ctrl = s.control_metrics(s.benchmarks(p,bounds))
    r = next(r for r in s.GRID if r["context"]=="active" and r["threshold"]==20)
    row = s.external(p,0,r|{"ordinal":1},ctrl)
    w = row["windows"][0]
    assert set(w["blocks"]) == {"2","5"} and w["blocks"]["5"] == w["intervals"]
    assert "ablation" in w["intervals"] and "passive" in w["intervals"]
    assert w["ablation"]["base"]["metrics"]["count"] >= w["metrics"]["count"]
    assert "minimum_daily_margin" in w["funded"]
    cash = s.external(p,0,None,ctrl)
    assert cash["windows"][0]["funded"]["state"]=="pending"
    assert not cash["eligible"] and not cash["metrics"]["count"]
    assert s.decision([cash])["outcome"]=="incomplete"
    assert s.decision([cash|{"fold":i} for i in range(3)])["outcome"]=="cash"
    bad = deepcopy(w)
    bad["curve"][40][0] += 3600
    with pytest.raises(ValueError):
        s.intervals(bad["curve"],{"reference":ctrl["curve"]},0)


def test_cash_or_incomplete_never_count_as_exploratory_candidate():
    rows = [dict(fold=i,stage="external",rule={"number":i+1},reasons=[],
                 metrics=dict(net=.01,gross=.012,adverse=.002,reference=-.04,excess=.05,passive=.02))
            for i in range(3)]
    assert s.decision(rows)["candidate"]
    rows[0]["metrics"]["adverse"] = -.004
    assert s.decision(rows)["outcome"]=="insufficient"
    rows[0]["metrics"]["adverse"] = 0
    rows[0]["rule"] = None
    assert not s.decision(rows)["candidate"]
    with pytest.raises(ValueError):
        s.decision(rows[:2]+rows[1:2])


def test_daily_paired_bands_do_not_mix_discontinuous_periods():
    base = [[i*3600,10000+i,0] for i in range(22*24+1)]
    ref = [[t,10000+2*i,0] for i,(t,_,_) in enumerate(base)]
    bands = s.intervals(base,{"reference":ref,"same":base},0)
    assert set(bands)=={"2","5","10","20"}
    for b in bands.values():
        assert b["net"]==pytest.approx([.0024,.0024])
        assert b["excess"]==pytest.approx([-.0024,-.0024])
        assert b["same"]==[0,0]
    with pytest.raises(ValueError):
        s.intervals(base,{"reference":ref[1:]},0)


def test_minimum_funded_margin_is_distinct_from_terminal_balance():
    path = [[0,"10000","9500","9700","9900",1],[3600,"9900","9850","9870","10050",1]]
    result = s.economy.funded(path)
    assert result["state"]=="indeterminate"
    assert result["minimum_daily_margin"]==100
    assert result["possible_daily_margin"]==-100
    assert result["minimum_total_margin"]==500
    assert result["daily_margin"]==450
