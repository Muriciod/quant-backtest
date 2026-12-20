"""Comparación ficticia emparejada. Sin acceso a fuentes ni decisiones reales."""
from dataclasses import replace
from decimal import Decimal
from time import monotonic, process_time

from ..config import digest
from ..adaptive import search as old
from ..adaptive.contract import windows
from ..adaptive.panel import assemble
from . import calibration as lab, search

MODES = lab.RECIPE["modes"]
SIZES = lab.RECIPE["batches"]


def select(panel, fold, counts):
    """Los brazos fijos comparten todo el primer lote, incluido cada pronóstico."""
    config = panel.config
    interior = windows(config["design"], fold)[:-1]
    controls = [search.control_metrics(search.benchmarks(panel, b)) for b in interior]
    counts["simulations"] += 4*len(controls)
    results, legacy, selected = [], [], {}
    for batch, size in enumerate(SIZES):
        started = process_time()
        for rule in search.propose(config, fold, results, size):
            row = search.internal(panel, fold, rule, controls, detail=True)
            periods = row.pop("windows")
            counts["simulations"] += row["simulations"]
            if row["pruned"]:
                if not search._violations(periods[0], 0) or not row["reasons"]:
                    raise ValueError("Poda sin veto necesario.")
                counts["pruned"] += 1
            results.append(row)
            if batch == 0:
                if row["pruned"] and not old.failures(periods[0]["metrics"], False):
                    # La actividad adversa es obligatoria solo en V2. Completar V1 en su propio brazo.
                    for i in (1, 2):
                        periods.append(search._evaluate(panel, fold, interior[i], rule, controls[i], False))
                        counts["simulations"] += 2
                v1 = old._finish(fold, rule, periods)
                if v1["eligible"]:
                    legacy.append(v1)
        if batch == 0:
            best = min(legacy, key=lambda r: (-r["score"], r["rule"]["complexity"], r["rule"]["ordinal"]),
                       default=None)
            selected["v1"] = best["rule"] if best else None
            selected["v2"] = search.select(config, fold, results, size)
        else:
            selected["adaptive"] = search.select(config, fold, results, sum(SIZES))
        counts["adaptive_cpu_s" if batch else "shared_cpu_s"] += process_time()-started
    signatures = [r["signature"] for r in results]
    return selected, dict(proposals=[r["rule"]["number"] for r in results], prefix=digest(results),
                          eligible=[len(legacy), sum(r["eligible"] for r in results[:SIZES[0]]),
                                    sum(r["eligible"] for r in results)],
                          duplicate_initial=SIZES[0]-len(set(signatures[:SIZES[0]])),
                          duplicate=len(results)-len(set(signatures)))


def evaluate(panel, fold, selected, counts):
    bounds = windows(panel.config["design"], fold)[-1]
    controls = search.control_metrics(search.benchmarks(panel, bounds))
    oracle = lab.oracle(panel, bounds)
    counts["simulations"] += 6
    cache, outcomes = {}, {}
    for mode, rule in selected.items():
        key = digest(rule)
        if key not in cache:
            cache[key] = search.external(panel, fold, rule, controls)
            counts["simulations"] += cache[key]["simulations"]
        row = cache[key]
        window = row["windows"][0]
        passed = row["passes"] if mode != "v1" else not old.failures(window["metrics"], True)
        first = sum(Decimal(t["net"]) for t in window["trades"] if t["asset"] == "BTCUSDT")
        outcomes[mode] = dict(rule=rule, stage="external", fold=fold, metrics=window["metrics"],
                              reasons=row["reasons"], passed=passed, first_asset_usdt=float(first),
                              interval=window["intervals"]["net"], sha=row["windows_sha"])
    return outcomes, {s: {k:m[k] for k in ("net","count","long","short","risk")} for s,m in oracle.items()}


def run(seed, scenario):
    tick, cpu = monotonic(), process_time()
    count = dict(simulations=0, pruned=0, shared_cpu_s=0., adaptive_cpu_s=0.)
    before = search.cache_stats()
    config = dict(source="synthetic", design=lab.RECIPE["design"], seed=seed, scenario=scenario)
    panel = replace(assemble(dict(source="fictitious", design=config["design"], scenario="iid", seed=seed),
                             lab.synthetic(config)), config=config)
    outer = [windows(config["design"], i)[-1] for i in range(3)]
    frozen = [select(panel.prefix(start), i, count) for i,(start,_) in enumerate(outer)]
    results = [evaluate(panel.prefix(end), i, frozen[i][0], count) for i,(_,end) in enumerate(outer)]
    for key, total in search.cache_stats().items():
        count[key] = total-before[key]
    modes = {}
    for mode in MODES:
        rows = [r[mode] for r,_ in results]
        decision = old.decision(rows) if mode=="v1" else search.decision(rows)
        modes[mode] = dict(scenario=scenario, candidate=decision["candidate"], outcome=decision["outcome"],
                           favorable=sum(r["passed"] for r in rows), cash=sum(r["rule"] is None for r in rows),
                           risk=sum(r["metrics"]["risk"] for r in rows),
                           lower_positive=sum(r["interval"][0]>0 for r in rows),
                           first_asset_usdt=sum(r["first_asset_usdt"] for r in rows),
                           chosen=[r["rule"]["number"] if r["rule"] else None for r in rows],
                           net=[r["metrics"]["net"] for r in rows],
                           adverse=[r["metrics"]["adverse"] for r in rows],
                           fingerprints=[r["sha"] for r in rows])
    return dict(seed=seed, scenario=scenario, inputs=panel.hashes, counts=count, modes=modes,
                interior=[data for _,data in frozen], oracle=[o for _,o in results],
                active_s=monotonic()-tick, cpu_s=process_time()-cpu)
