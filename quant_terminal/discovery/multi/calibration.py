"""ASD-05. Campañas ficticias emparejadas. Una decisión por semilla y escenario."""
from collections import Counter
from dataclasses import replace

import numpy as np

from ..config import digest
from . import composer, search, synthetic
from .contract import ASSETS, CAL, RECIPE, SCENARIOS, batches, experiment, windows
from .features import Panel


def oracle(spec, bounds):
    if spec["source"] != "synthetic" or spec["scenario"] not in SCENARIOS or spec["design"] != "demo":
        raise ValueError("El oráculo solo admite el calendario artificial.")
    start, stop = bounds
    g = RECIPE["grammar"]
    t = np.arange(start, stop-g["purge_hours"])[:,None] + 2 + np.arange(4)
    forecast = 10000*(np.prod(1+synthetic.drift(spec,t)/10000,axis=1)-1)
    net = np.sign(forecast)*np.maximum(0,abs(forecast)-g["costs_bp"]["60"])
    return np.pad(net, ((0,g["purge_hours"]),(0,0)))


def _legacy(spec, series):
    from ..adaptive.panel import assemble
    from ..alpha import diagnostic as old

    cfg = dict(source="fictitious",design="demo",scenario="iid",seed=spec["seed"])
    panel = replace(assemble(cfg,series),config=spec)
    bounds = [windows("demo", k)[-1] for k in range(3)]
    counts = Counter()
    frozen = [old.select(panel.prefix(a),k,counts)[0]["adaptive"] for k,(a,_) in enumerate(bounds)]
    rows = [old.evaluate(panel.prefix(b),k,dict(adaptive=frozen[k]),counts)[0]["adaptive"]
            for k,(_,b) in enumerate(bounds)]
    return dict(legacy=old.search.decision(rows)["candidate"], legacy_cash=frozen.count(None),
                legacy_chosen=[r["number"] if r else None for r in frozen],
                legacy_simulations=counts["simulations"], inputs=panel.hashes)


def _arms(rows):
    general = [r for r in rows if r["rule"]["asset"] == "all"]
    simple = [r for r in rows if r["rule"]["family"] in ("ema","rsi","vwap","donchian")
              and not r["rule"]["confirm"] and r["rule"]["trigger"] == "now"
              and r["rule"]["context"] == "any" and r["rule"]["meta"] == "single"
              and r["rule"]["model"] == "rule"]
    flat = [r for r in rows if r["rule"]["profile"] == "flat1"]
    raw = [r | dict(score=r["parts"]["floor"],eligible=not set(r["reasons"])-{"score"})
           for r in rows if not r["pruned"]]
    return {name:search.selected(pool) for name,pool in
            dict(primary=rows,generalist=general,simple=simple,flat1=flat,raw=raw).items()}


def _select(panel, spec, fold, stats):
    seen, rows, offset = set(), [], 0
    for size in batches(spec):
        batch = search.propose(spec, fold, [60,240], rows, seen, offset, size)
        offset += size+len(batch["duplicates"])
        for item in batch["rules"]:
            row = search.internal(panel,spec,fold,item["rule"],stats,calibration=True)
            rows.append(row | dict(ordinal=item["ordinal"]))
    chosen = _arms(rows)
    target = ASSETS[spec["seed"]%5] if spec["scenario"] == "partial" else None
    relevant = [r for r in rows if not target or r["rule"]["asset"] == target]
    funnel, reasons = Counter(), Counter()
    for r in relevant:
        reasons.update(r["reasons"])
        for w in r["periods"]:
            funnel.update(w["info"]["funnel"])
        if r["pruned"] and target:
            remaining = windows("demo",fold)[len(r["periods"]):-1]
            completed = r["periods"] + [search.window(panel,spec,b,r["rule"],stats) for b in remaining]
            if search.score(completed,r["rule"]["complexity"])["eligible"]:
                raise ArithmeticError("La poda ocultó una regla elegible.")
    diag = dict(trials=len(rows), proposals=offset, signature=digest(rows), target=target,
                proposed=len(relevant), eligible=sum(r["eligible"] for r in relevant),
                selected=chosen["primary"] in relevant, pruned=sum(r["pruned"] for r in relevant),
                rejected=dict(reasons), funnel=dict(funnel),
                liquidations=sum(w[s]["liquidations"] for r in rows for w in r["periods"]
                                 for s in ("base","adverse")))
    return {k:r["rule"] if r else None for k,r in chosen.items()},diag


def run(seed, scenario):
    spec = experiment(dict(source="synthetic",scenario=scenario,seed=seed),"test")
    series = list(synthetic.series(spec)) if scenario in synthetic.old.SCENARIOS else None
    frames = synthetic.frames(spec,rows=series)
    stats = Counter()

    def prefix(h):
        return Panel({step:{k:v[:h*60//step] for k,v in f.items()} for step,f in frames.items()})

    bounds = [windows("demo",k)[-1] for k in range(3)]
    frozen, diagnostics = zip(*[_select(prefix(a),spec,k,stats) for k,(a,_) in enumerate(bounds)],strict=True)
    arms = {k:[] for k in frozen[0]}
    opportunities = []
    for k,b in enumerate(bounds):
        panel, cache = prefix(b[1]), {}
        for arm,rule in frozen[k].items():
            key = digest(rule)
            if key not in cache:
                cache[key] = search.external(panel,spec,k,rule,stats,detail=False)
            arms[arm].append(cache[key])
        window = search.window(panel,spec,b,composer.baseline(),stats,oracle=oracle(spec,b))
        opportunities.append({s:window[s]["net"] for s in ("base","adverse")})
    rows = arms.pop("primary")
    decision = search.decision(rows)
    legacy = _legacy(spec,series) if series else dict(legacy=None,legacy_cash=None)
    return dict(seed=seed,scenario=scenario,diagnostics=list(diagnostics),stats=dict(stats),**decision,**legacy,
                chosen=[r["rule"] for r in rows],favorable=sum(r["eligible"] for r in rows),
                oracle=all(min(w.values())>0 for w in opportunities), oracle_net=opportunities,
                liquidations=sum(r["window"][s]["liquidations"] for r in rows for s in ("base","adverse")),
                arms={k:search.decision(v)["candidate"] for k,v in arms.items()})


def aggregate(rows):
    from scipy.stats import binomtest

    counts, seen = {}, set()
    for r in rows:
        name, key = r["scenario"], (r["seed"],r["scenario"])
        if (name not in SCENARIOS or key in seen or type(r["candidate"]) is not bool
                or not 0 <= r["cash"] <= 3 or not 0 <= r["favorable"] <= 3-r["cash"]
                or r["candidate"] and r["favorable"] != 3):
            raise ValueError("Campaña duplicada o decisión inválida.")
        seen.add(key)
        c = counts.setdefault(name,dict(n=0,candidates=0,cash=0,liquidations=0,legacy_n=0,legacy=0,
                                        legacy_cash=0,oracle=0,arms=Counter(),favorable=0,paired_wins=0,
                                        paired_losses=0,diagnostics=Counter(),rejected=Counter(),funnel=Counter()))
        c["n"] += 1
        c["candidates"] += r["candidate"]
        for k in ("cash","liquidations","oracle","favorable"):
            c[k] += r[k]
        if r["legacy"] is not None:
            c["legacy_n"] += 1
            c["legacy"] += r["legacy"]
            c["legacy_cash"] += r["legacy_cash"]
            c["paired_wins"] += r["candidate"] and not r["legacy"]
            c["paired_losses"] += not r["candidate"] and r["legacy"]
        c["arms"].update({k:int(v) for k,v in r["arms"].items()})
        for d in r["diagnostics"]:
            c["diagnostics"].update({k:int(d[k]) for k in ("proposed","eligible","selected","pruned","liquidations")})
            for k in ("funnel","rejected"):
                c[k].update(d[k])
    for c in counts.values():
        n, k = c["n"], c["candidates"]
        c.update(interval=list(binomtest(k,n).proportion_ci(CAL["confidence"],method="exact")),
                 upper95=binomtest(k,n,alternative="less").proportion_ci(CAL["confidence"],method="exact").high)
        if c["legacy_n"]:
            paired = binomtest(c["legacy"],c["legacy_n"])
            c["legacy_interval"] = list(paired.proportion_ci(CAL["confidence"],method="exact"))
    return counts
