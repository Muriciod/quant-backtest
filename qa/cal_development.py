"""Controles CAL-032 acotados. Sin semillas de la evaluación reservada."""
from collections import Counter
import json
from pathlib import Path
from time import perf_counter, process_time

import numpy as np
import psutil

from quant_terminal.discovery.config import digest
from quant_terminal.discovery.diagnosis import engine, verify_reference
from quant_terminal.discovery.diagnosis.experiment import judge, paired
from quant_terminal.discovery.diagnosis.panels import CASES, generate
from quant_terminal.discovery.multi import composer, margin, search
from quant_terminal.discovery.multi.campaign import Prices
from quant_terminal.discovery.multi.contract import windows
from quant_terminal.discovery.workers import initialize


def _constant(n, quote):
    fields = "open high low close mark_open mark_high mark_low mark_close".split()
    f = {k: np.full((n,5), 100.) for k in fields}
    for k, value in dict(funding=0, funding_mark=0, funding_delay_ms=0, atr=.01, quote=quote).items():
        f[k] = np.full((n,5), float(value))
    return f, np.zeros((n,5))


def clocks():
    result = {}
    for step in (15, 60, 240):
        day = 1440//step
        f, pred = _constant(day*12, 500000)
        opens = np.arange(12)*day+day//3
        pred[opens-2] = [1,-1,1,-1,1]
        exits = opens+day//2
        f["open"][exits] = 100+pred[opens-2]
        f["high"][exits], f["low"][exits] = 101., 99.
        # Señal exógena de prueba. El reloj de doce horas no se agrega a la gramática.
        rule = dict(step=step, horizon=day//2, profile="flat1", exit="time")
        base = margin.simulate(f, 0, len(pred), pred, rule, detail=True)
        m = base["metrics"]
        result[str(step)] = dict(signals=int(np.count_nonzero(pred)), count=m["count"], days=m["days"],
                                 hours=sum(t["exit"]-t["entry"] for t in base["trades"])/3600,
                                 costs=m["costs"], net=m["net"], gross=m["gross"],
                                 stress=margin.simulate(f, 0, len(pred), pred, rule, "adverse")["metrics"]["net"])
    return result


def leverage(quote=9_000_000):
    f, pred = _constant(12, quote)
    pred[0] = 1
    f["open"][6] = f["high"][6] = 101.
    out = {}
    for name in margin.SPEC["profiles"]:
        rule = composer.compose(composer.baseline(), profile=name)
        m = margin.simulate(f, 0, len(pred), pred, rule)["metrics"]
        out[name] = dict(margin=m["max_margin"], exposure=m["max_exposure"], risk=m["max_risk_usdt"],
                         gross=m["gross_usdt"], net=m["net_usdt"], maintenance=m["max_maintenance"])
    return out


def cohorts():
    out = []
    for case in ("both", "localized"):
        frames, truth = generate(case, 3200004, "development")
        panel = composer.Panel(Prices({}, frames).prefix(936).frames)
        for asset in composer.G["assets"]:
            rule = composer.compose(truth.rule, asset=asset)
            row = search.internal(panel, {"design":"demo"}, 0, rule, Counter(), detail=True)
            hours = sum((t["exit"]-t["entry"])/3600 for p in row["periods"] for t in p["base_detail"]["trades"])
            r = engine.compact(row, 0)
            out.append(dict(case=case, asset=asset, target=asset==truth.rule["asset"], trials=1,
                            eligible=row["eligible"], hours=hours, stress_bp=10000*r["stress"],
                            net_bp=10000*r["net"], score=r["score"], reasons=r["reasons"], **r["metrics"]))
    return out


def summarize(result):
    return dict(panel=result["panel"], frozen=result["frozen"],
                viable=(result["control"]["causal"] or {}).get("viable"),
                oracle=result["control"]["oracle"]["profitable"],
                engines={v: {k: run[k] for k in ("success", "matches", "cash", "candidate", "mechanism", "stats")} |
                         dict(loss=[f["loss"] for f in run["folds"]],
                              choices=[(f["choice"] or {}).get("rule") for f in run["folds"]],
                              agreement=[f["agreement"] for f in run["folds"]],
                              injected=(run["injected"] or {}).get("success"))
                         for v, run in result["engines"].items()})


def development(mode):
    versions = (engine.REFERENCE, engine.VARIANT)
    if mode == "components":
        versions += ("coverage", "neighbors", "distinct")
    for i, case in enumerate(CASES):
        if mode == "components" and i > 5:
            continue
        if mode == "corrections" and case not in ("gap", "friction"):
            continue
        market, search_key = (3200001+i, 30401+i) if mode == "components" else (3210001+i, 40401+i)
        timers = {}
        record = paired(case, market, search_key, "development" if mode == "components" else "verification",
                        versions=versions, timings=timers)
        yield dict(case=case, market=market, search=search_key, costs=timers, **summarize(record))


def scale(case, design):
    mirror = design == "mirror"
    data, truth = generate(case, 3200020, "development", design, quarters=True)
    prices = Prices({}, data)
    sizes = (400, 100) if mirror else (12, 8, 20, 20)
    full, elapsed = {}, {}
    for version in (engine.REFERENCE, engine.VARIANT):
        full[version], elapsed[version] = [], []
        for fold in range(3):
            cut = prices.prefix(windows(design, fold)[-1][0])
            wall, cpu = perf_counter(), process_time()
            pulses = []
            def measure(i, record, rows):
                if rows is not None:
                    pulses.append(dict(seconds=perf_counter()-wall, cpu=process_time()-cpu))
            run = engine.select(cut.frames, design, fold, version, 30420, sizes, measure)
            full[version].append(run)
            elapsed[version].append(pulses)
    for cap in (["500"] if mirror else ["20", "60", "cpu"]):
        blind = {}
        for version, runs in full.items():
            limited = []
            for k, run in enumerate(runs):
                count = sum(t["cpu"] <= 1.5 for t in elapsed[version][k]) if cap == "cpu" else (
                    2 if cap in ("20","500") else 4)
                batches = run["batches"][:count]
                n = sum(b["size"] for b in batches)
                trials = run["trials"][:n]
                stats = dict(done=n, proposed=n+sum(b["duplicates"] for b in batches),
                             eligible=sum(r["eligible"] for r in trials), pruned=sum(r["pruned"] for r in trials))
                limited.append(dict(trials=trials, batches=batches, chosen=search.selected(trials), stats=stats))
            blind[version] = limited
        cost = {}
        for trace in (False, True):
            start, cpu = perf_counter(), process_time()
            data = judge(prices, truth, blind, design, trace=trace)
            cost[str(trace)] = dict(seconds=perf_counter()-start, cpu=process_time()-cpu)
            summary = summarize(data)
            if not trace:
                baseline = digest(summary)
            elif baseline != digest(summary):
                raise ValueError("La traza alteró la decisión.")
        yield dict(case=case, design=design, market=3200020, search=30420, cap=cap,
                   elapsed=elapsed, instrumentation=cost, **summary)


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("components", "verification", "scale", "mirror", "corrections"))
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    initialize()
    verify_reference()
    mode = args.mode
    start, cpu = perf_counter(), process_time()
    runs = (development(mode) if mode in ("components", "verification", "corrections") else
            (r for case in (["both"] if mode=="mirror" else ["both","iid"])
             for r in scale(case, "mirror" if mode=="mirror" else "demo")))
    with args.destination.open("x", encoding="utf-8") as out:
        for row in runs:
            record = row | dict(wall_s=perf_counter()-start, cpu_s=process_time()-cpu,
                                peak_mib=psutil.Process().memory_info().peak_wset/2**20)
            print(json.dumps(record, ensure_ascii=False, allow_nan=False, sort_keys=True), file=out, flush=True)
            print(row["case"], row.get("cap", ""), round(record["cpu_s"], 2), flush=True)
            if record["cpu_s"] >= 900:
                raise RuntimeError("Tope de desarrollo alcanzado.")


if __name__ == "__main__":
    main()
