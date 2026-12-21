"""Quien corrige recibe las decisiones ya congeladas. La búsqueda no importa este módulo."""
from collections import Counter
from time import process_time, perf_counter

import numpy as np

from ..adaptive.contract import first
from ..config import ASSETS, digest
from ..multi import composer, search
from ..multi.campaign import Prices
from ..multi.contract import windows
from . import engine
from .panels import generate
from .trace import explain


def mechanism(rule):
    # Margen y salida pueden cambiar la ejecución, pero no la señal propuesta.
    if rule:
        return {k: v for k, v in rule.items() if k not in ("profile", "exit", "complexity")}


def agreement(a, b):
    union = int(np.count_nonzero((a != 0) | (b != 0)))
    return int(np.count_nonzero(a*b > 0))/union if union else None


def planted(signals, design, start):
    epoch = int(first(design).timestamp())
    cells = []
    for j, asset in enumerate(ASSETS):
        for sign, direction in ((1, "Long"), (-1, "Short")):
            indices = np.flatnonzero(signals[:-composer.G["purge_hours"], j]*sign > 0)
            if indices.size:
                cells.append(dict(asset=asset, direction=direction, count=len(indices),
                                  available=epoch+(start+int(indices[0])+1)*3600))
    return cells


def _score(rows, known):
    decision = search.decision(rows)
    match = bool(known and all(mechanism(row["rule"]) == mechanism(known) for row in rows))
    return decision | dict(mechanism=match, success=match and decision["candidate"])


def _loss(match, chosen, outer, known):
    if not known:
        return "sin regla observable"
    if not match:
        return "propuesta"
    if not any(r["eligible"] for r in match):
        r = min(match, key=lambda x: (x["score"] is None, -(x["score"] or 0), x["ordinal"]))
        return "poda" if r["pruned"] else r["reasons"][0]
    if chosen not in match:
        return "ranking"
    if not outer["eligible"]:
        return "exterior · " + outer["reasons"][0]
    return "recuperada en el corte"


def _public(row):
    return {k: row[k] for k in ("rule", "fold", "net", "stress", "eligible", "reasons")} | dict(
        base=row["window"]["base"], adverse=row["window"]["adverse"],
        veto=row["window"]["base_veto"], info=row["window"]["info"])


def _example(panel, trials, winner, known, design, k):
    # Si la búsqueda se abstuvo, el ejemplo procede de interiores, nunca de un exterior hipotético.
    chosen = winner or next((r for r in trials if mechanism(r["rule"]) == mechanism(known)), trials[0])
    bounds = windows(design, k)[0]
    trace = explain(panel, chosen["rule"], bounds, design)
    return trace | dict(ordinal=chosen["ordinal"], rule=chosen["rule"], bounds=list(bounds))


def _counts(trials):
    first, overlap, actions, families = Counter(), Counter(), Counter(), Counter()
    for r in trials:
        if r["reasons"]:
            first[r["reasons"][0]] += 1
        overlap.update(r["reasons"])
        actions.update(r["veto"])
        families[r["rule"]["family"]] += 1
    return dict(first=dict(first), overlap=dict(overlap), execution=dict(actions), families=dict(families))


def judge(prices, truth, blind, design, trace=True):
    spec, known = dict(design=design), truth.rule
    counts = Counter()
    causal, frozen, examples, forced = [], {}, {}, {}
    bounds = [windows(design, k)[-1] for k in range(3)]
    for version, runs in blind.items():
        if len(runs) != 3 or any(run["chosen"] != search.selected(run["trials"]) for run in runs):
            raise ValueError("Las tres elecciones ciegas deben estar cerradas.")
        frozen[version] = [run["chosen"] for run in runs]
        examples[version], forced[version] = [], []
    seal = digest(frozen)
    for k, (a, _) in enumerate(bounds):
        panel = composer.Panel(prices.prefix(a).frames)
        if known:
            causal.append(engine.compact(search.internal(panel, spec, k, known, counts), -1))
        for version, runs in blind.items():
            trials = runs[k]["trials"]
            if known:
                forced[version].append(engine.insert(trials, causal[k]))
            if trace:
                examples[version].append(_example(panel, trials, frozen[version][k], known, design, k))

    controls, oracle, samples = [], [], []
    rows, injected = {v: [] for v in blind}, {v: [] for v in blind}
    opportunities, similarity = [], {v: [] for v in blind}
    for k, (a, b) in enumerate(bounds):
        panel = composer.Panel(prices.prefix(b).frames)
        edge = truth.edge_bp[a:b].copy()
        edge[-composer.G["purge_hours"]:] = 0
        opportunities.append(planted(truth.direction[a:b], design, a))
        pred = np.sign(edge)*np.maximum(abs(edge)-15, 0)
        if known:
            controls.append(search.external(panel, spec, k, known, counts, detail=False))
            ideal = composer.signals(panel, known, a, b)[0]
            if trace:
                samples.append(explain(panel, known, (a, b), design))
        privileged = search.window(panel, spec, (a, b), composer.baseline(), counts, oracle=pred)
        oracle.append({s: privileged[s]["net"] for s in ("base", "adverse")} |
                      dict(approved=int(np.count_nonzero(pred)), count=privileged["base"]["count"]))
        for version in blind:
            for target, choices in ((rows, frozen), (injected, forced)):
                if choices[version]:
                    choice = choices[version][k]
                    # El control conoce la regla solo después del cierre de los tres rankings.
                    panel.cache.clear()
                    target[version].append(search.external(panel, spec, k, choice["rule"] if choice else None,
                                                           counts, detail=False))
            winner = frozen[version][k]
            similarity[version].append(agreement(ideal, composer.signals(panel, winner["rule"], a, b)[0])
                                       if known and winner and winner["rule"]["step"] == 60 else None)
    if digest(frozen) != seal:
        raise ArithmeticError("Una elección cambió después del cierre.")
    ref = None
    if known:
        decision = search.decision(controls)
        ref = dict(rule=known, interior=causal, exterior=list(map(_public, controls)), traces=samples,
                   viable=decision["candidate"] and all(r["eligible"] for r in causal), **decision)
    control = dict(planted=sum(c["count"] for fold in opportunities for c in fold),
                   opportunities=opportunities, causal=ref, oracle=dict(
        profitable=all(min(m["base"], m["adverse"]) > 0 for m in oracle), windows=oracle))
    outcomes = {}
    for version, sets in blind.items():
        folds, matches, stats = [], 0, Counter()
        for k, (run, outer) in enumerate(zip(sets, rows[version], strict=True)):
            trials, choice = run["trials"], run["chosen"]
            stats.update(run["stats"])
            match = [r for r in trials if mechanism(r["rule"]) == mechanism(known)]
            matches += len(match)
            relevant = match if known else []
            sample = trials if len(trials) <= 100 else trials[:20]
            rank = sorted((r for r in trials if r["eligible"]), key=search.order)
            place = next((i+1 for i, r in enumerate(rank) if r in match), None)
            folds.append(dict(choice=choice, matches=len(match), eligible_matches=sum(r["eligible"] for r in match),
                              match_rank=place, agreement=similarity[version][k],
                              loss=_loss(relevant, choice, outer, known), outer=_public(outer),
                              trace=examples[version][k] if trace else None,
                              injected_choice=forced[version][k] if known else None,
                              batches=run["batches"], trials=sample, stats=run["stats"], **_counts(trials)))
        summary = _score(rows[version], known)
        outcomes[version] = summary | dict(folds=folds, matches=matches, done=stats["done"],
                                          proposed=stats["proposed"], stats=dict(stats),
                                          injected=_score(injected[version], known) if known else None)
    return dict(control=control, engines=outcomes, frozen=seal, panel=prices.hashes)


def paired(case, market_seed, search_seed, law, *, versions=(engine.REFERENCE, engine.VARIANT),
           sizes=(12, 8), quarters=False, trace=True, timings=None):
    """Banco acotado de desarrollo y verificación. La evaluación tiene un lanzador con diario."""
    if law not in ("development", "verification"):
        raise ValueError("La evaluación reservada exige el lanzador registrado.")
    frames, truth = generate(case, market_seed, law, quarters=quarters)
    data = Prices({}, frames)
    blind = {}
    for version in versions:
        start, cpu = perf_counter(), process_time()
        blind[version] = [engine.select(data.prefix(windows("demo", k)[-1][0]).frames, "demo",
                                        k, version, search_seed, sizes) for k in range(3)]
        if timings is not None:
            timings[version] = dict(seconds=perf_counter()-start, cpu=process_time()-cpu)
    start, cpu = perf_counter(), process_time()
    result = judge(data, truth, blind, "demo", trace)
    if timings is not None:
        timings["judge"] = dict(seconds=perf_counter()-start, cpu=process_time()-cpu)
    return result
