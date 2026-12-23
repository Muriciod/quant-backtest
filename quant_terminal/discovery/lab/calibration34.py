"""CAL-034. Corrección pareada de búsquedas ciegas sobre prefijos ficticios."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import fmean
import sys
from time import perf_counter, process_time

import numpy as np

from ..config import digest
from ..diagnosis import contract, engine, experiment, panels, statistics
from ..multi import composer, search
from ..multi.campaign import Prices
from ..multi.contract import windows
from ..multi.data import aggregate
from . import calibration

PROTOCOL = "4abc0494cb1f5b9d381eca8a1620ce02acddd68dbccd6d578ff833d8f41f38ac"
REFERENCE = "04eee71d765b7b82f630d905b290d1a00e3f18aff86ee61d313593013387edae"
CASES = calibration.CASES
PRIMARY = panels.STRONG + panels.NULLS
ARMS = ("0.32.0", "0.33.0", "0.34.0")
STAGES = dict(development=18, verification=18, evaluation=2008)
SEEDS = dict(development=3401000, verification=3411000, evaluation=3421000)
COST = 180


def verify():
    contract.read_recipe()
    protocol = contract.PROTOCOL_PATH.with_name("protocolo-cal-034.md")
    if sha256(protocol.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != PROTOCOL:
        raise ValueError("Cambió el protocolo CAL-034.")
    if not getattr(sys, "frozen", False) and sha256(Path(calibration.__file__).read_bytes()).hexdigest() != REFERENCE:
        raise ValueError("Cambió el comparador CAL-033.")


def case_at(index, stage="development"):
    if type(stage) is not str or stage not in STAGES or type(index) is not int or not 0 <= index < STAGES[stage]:
        raise ValueError("Panel fuera del registro CAL-034.")
    return CASES[index] if index < len(CASES) else PRIMARY[(index-len(CASES)) % len(PRIMARY)]


def market(index, stage="development"):
    case = case_at(index, stage)
    if stage == "evaluation" and not getattr(sys, "frozen", False):
        raise ValueError("La reserva CAL-034 requiere inicio expreso desde el ejecutable.")
    seed = SEEDS[stage]+index
    if case in panels.CASES:
        return panels.generate(case, seed, stage)
    # Mismas tres intervenciones que CAL-033 con otra semilla y ley de innovación.
    frames, truth = panels.generate("both", seed, stage)
    frame, pulse = frames[60], truth.direction
    side = pulse.copy()
    if case == "spurious":
        side[windows("demo", 0)[-1][0]-6:] = 0
    else:
        prior = np.vstack([np.zeros(5), frame["quote"][:-1]]) > 4e6
        side *= np.where(prior, 1, 0 if case == "sequential" else -1)
    original = frame["close"]/frame["open"]
    adjusted = original.copy()
    for lag in range(2, 6):
        adjusted[lag:] += .0038*(side-pulse)[:-lag]
    frame["close"] *= np.cumprod(adjusted/original, axis=0)
    frame["mark_close"] = frame["close"]*(1+pulse*.0008)
    for prefix in ("", "mark_"):
        close = frame[prefix+"close"]
        opening = np.vstack([np.full(5, 100.), close[:-1]])
        frame[prefix+"open"] = opening
        frame[prefix+"high"] = np.maximum(opening, close)*1.0006
        frame[prefix+"low"] = np.minimum(opening, close)*.9994
    frame["volume"] = 2*frame["quote"]/(frame["open"]+frame["close"])
    frame["buy"] = frame["volume"]*(.5+.3*pulse)
    frame["funding_mark"][::8] = frame["mark_open"][::8]
    frames[240] = aggregate(frame, 4)
    return frames, panels.Truth(side, 10000*((1+.0038*side)**4-1), None)


def specialists(rows):
    parents = engine.parents(rows)
    if not parents:
        return calibration.agenda("0.33.0")[15:]
    return [composer.compose(parents[0]["rule"], asset=a) for a in composer.G["assets"][1:]]


def _selection(rows, batches):
    return dict(chosen=search.selected(rows), trials=rows, batches=batches,
                stats=dict(done=len(rows), proposed=len(rows), eligible=sum(r["eligible"] for r in rows),
                           simulations=2*sum(r["windows"] for r in rows)))


def increment(pair, anchor):
    # La poda puede cortar una de las dos reglas antes. El delta usa el prefijo compartido.
    common = min(len(pair), len(anchor))
    if not common or any(a["bounds"] != b["bounds"] for a, b in zip(pair, anchor)):
        raise ValueError("Ventanas interiores no comparables.")
    return dict(windows=[len(pair), len(anchor)], common=common,
                net=fmean(a["base"]["net"]-b["base"]["net"] for a, b in zip(pair, anchor)),
                adverse=fmean(a["adverse"]["net"]-b["adverse"]["net"] for a, b in zip(pair, anchor)),
                active=sum(w["info"]["funnel"]["selected"] for w in pair[:common]),
                unfiltered=sum(w["info"]["funnel"]["selected"] for w in anchor[:common]))


def select(frames, fold, arm, seed):
    if arm == ARMS[0]:
        return calibration.select(frames, fold, arm, seed)
    if arm not in ARMS[1:]:
        raise ValueError("Motor fuera del registro CAL-034.")
    engine.validate(frames, windows("demo", fold)[-1][0])
    panel, stats, rows, batches = composer.Panel(frames), Counter(), [], []
    anchors, incremental = {}, {}
    for size in ((20,) if arm == ARMS[1] else (15, 5)):
        rules = calibration.agenda("0.33.0")[:size] if not rows else specialists(rows[:12])
        for rule in rules:
            row = search.internal(panel, {"design": "demo"}, fold, rule, stats)
            family = rule["family"]
            if rule["confirm"]:
                incremental[family] = increment(row["periods"], anchors[family])
            elif rule["asset"] == "all":
                anchors[family] = row["periods"]
            rows.append(engine.compact(row, len(rows)))
        batches.append(dict(size=size, sha=digest(rows[-size:])))
    return _selection(rows, batches) | dict(incremental=incremental)


def _blind(prices, seed):
    blind, timings = {}, {}
    for arm in ARMS:
        start, cpu = perf_counter(), process_time()
        runs = []
        for fold in range(3):
            # Una vista de NumPy conservaría el exterior completo accesible desde .base.
            prefix = prices.prefix(windows("demo", fold)[-1][0])
            frames = {s: {k: x.copy() for k, x in f.items()} for s, f in prefix.frames.items()}
            run = select(frames, fold, arm, seed)
            rows = run["trials"]
            if len(rows) != 20 or len({digest(r["rule"]) for r in rows}) != 20:
                raise ValueError("Presupuesto incompleto o duplicado en CAL-034.")
            runs.append(run)
        timings[arm] = dict(seconds=perf_counter()-start, cpu=process_time()-cpu)
        blind[arm] = runs
    # El presupuesto menor es un prefijo idéntico. Juzgarlo una sola vez.
    blind["12"] = []
    for group in zip(*(blind[arm] for arm in ARMS), strict=True):
        rows = group[0]["trials"][:12]
        if any(r["trials"][:12] != rows for r in group[1:]):
            raise ValueError("Los presupuestos menores no coinciden.")
        blind["12"].append(_selection(rows, [dict(size=12, sha=digest(rows))]))
    return blind, timings


def _diagnose(fold, known):
    rows, choice = fold["trials"], fold["choice"]
    matches = [r for r in rows if experiment.mechanism(r["rule"]) == experiment.mechanism(known)]
    selected = choice in matches
    fold["stages"] = dict(represented=known is not None, generated=len(matches), evaluated=len(matches),
                          pruned=sum(r["pruned"] for r in matches), eligible=fold["eligible_matches"],
                          rank=fold["match_rank"], selected=selected,
                          exterior=fold["outer"]["eligible"] if selected else None)


def _summarize(result, prices, truth, runs):
    for k, fold in enumerate(result["folds"]):
        _diagnose(fold, truth.rule)
        fold["incremental"] = runs[k].get("incremental", {})
        winner = fold["choice"]
        if truth.rule is None and winner and winner["rule"]["step"] == 60:
            start, stop = windows("demo", k)[-1]
            panel = composer.Panel(prices.prefix(stop).frames)
            prediction = composer.signals(panel, winner["rule"], start, stop)[0]
            actual = truth.direction[start:stop].copy()
            actual[-composer.G["purge_hours"]:] = 0
            fold["agreement"] = experiment.agreement(actual, prediction)
    agreement = [f["agreement"] for f in result["folds"]]
    return dict(exact=result["success"], mechanism=result["mechanism"], candidate=result["candidate"],
                agreement=agreement, functional=all(x is not None and x >= .80 for x in agreement),
                net=result["mean"], adverse=result["adverse"], trials=result["done"],
                proposed=result["proposed"], simulations=result["stats"]["simulations"],
                loss=[f["loss"] for f in result["folds"]],
                injected=result["injected"]["success"] if result["injected"] else None)


def run(index, stage="development", freeze=None):
    start, cpu = perf_counter(), process_time()
    case = case_at(index, stage)
    verify()
    frames, truth = market(index, stage)
    prices = Prices({}, frames)
    blind, timings = _blind(prices, digest(["CAL-034", "proposals", stage, index]))
    seal = digest({arm: [r["chosen"] for r in runs] for arm, runs in blind.items()})
    if freeze:
        freeze(seal)
    detail = experiment.judge(prices, truth, blind, "demo", trace=False)
    if detail["frozen"] != seal:
        raise ValueError("Cambió una selección CAL-034 después de congelarla.")
    results = {arm: _summarize(r, prices, truth, blind[arm]) for arm, r in detail["engines"].items()}
    arms = {arm: results[arm] | timings[arm] | dict(budget12=results["12"]) for arm in ARMS}
    control = detail["control"]
    summary = dict(index=index, stage=stage, case=case, arms=arms, seal=seal, sha=digest(detail),
                   oracle=control["oracle"]["profitable"], calls=0,
                   causal=control["causal"]["viable"] if control["causal"] else None,
                   seconds=perf_counter()-start, cpu=process_time()-cpu)
    return summary | dict(receipt=digest(summary)), detail


def _paired(before, after):
    gain = sum(b and not a for a, b in zip(before, after, strict=True))
    harm = sum(a and not b for a, b in zip(before, after, strict=True))
    n = len(before)
    return dict(gain=statistics.rate(gain, n), harm=statistics.rate(harm, n),
                delta=(gain-harm)/n if n else None)


def stratum(case, rows):
    n = len(rows)
    tested = [r["causal"] for r in rows if r["causal"] is not None]
    arms, success = {}, {}
    for arm in ARMS:
        results = [r["arms"][arm] for r in rows]
        metrics, budget = {}, {}
        for key in ("exact", "mechanism", "functional", "candidate"):
            values = [r[key] for r in results]
            prefix = [r["budget12"][key] for r in results]
            metrics[key] = statistics.rate(sum(values), n)
            budget[key] = dict(prefix=statistics.rate(sum(prefix), n), **_paired(prefix, values))
        arms[arm] = metrics | dict(budget=budget)
        success[arm] = [not r["candidate"] if case in panels.NULLS else r["exact"] for r in results]
    comparisons = {ref: _paired(success[ref], success[ARMS[2]]) for ref in ARMS[:2]}
    return dict(n=n, causal=statistics.rate(sum(tested), len(tested)), arms=arms, comparisons=comparisons)


def decision(cases):
    """Solo los diez estratos primarios completos pueden resolver una puerta."""
    if any(cases[name]["n"] != 200 for name in PRIMARY):
        raise ValueError("Tamaño insuficiente para resolver CAL-034.")
    positives = [cases[name] for name in panels.STRONG]
    negatives = [cases[name] for name in panels.NULLS]
    viable = [s["causal"]["n"] == 200 and s["causal"]["limits"][0] >= statistics.POWER
              for s in positives]
    recovery = [s["arms"][ARMS[2]]["exact"]["limits"] for s in positives]
    errors = [s["arms"][ARMS[2]]["candidate"]["limits"] for s in negatives]
    detection = all(low >= statistics.POWER for low, _ in recovery)
    controlled = all(high <= statistics.FALSE for _, high in errors)
    stable = all(s["comparisons"][ref]["harm"]["limits"][1] <= statistics.MARGIN
                 for s in positives+negatives for ref in ARMS[:2])
    gains = {}
    for ref in ARMS[:2]:
        pairs = [s["comparisons"][ref] for s in positives]
        gains[ref] = fmean(p["gain"]["limits"][0]-p["harm"]["limits"][1] for p in pairs)
    bad = any(low > statistics.FALSE for low, _ in errors) or any(
        ok and high < statistics.POWER for ok, (_, high) in zip(viable, recovery))
    common = all(viable) and controlled and stable
    absolute = common and detection
    relative = common and min(gains.values()) > 0
    status = ("desfavorable" if bad else "aptitud reducida" if absolute else
              "mejora relativa" if relative else "inconcluso")
    return dict(status=status, relative=relative, ready=False,
                primary=dict(causal=all(viable), detection=detection, false_control=controlled,
                             stable=stable, gain_lower=gains, absolute=absolute))


def assess(rows, stage="development"):
    case_at(0, stage)
    planned = STAGES[stage]
    groups = {name: [] for name in CASES}
    seen = set()
    for row in rows:
        index = row.get("index")
        case = case_at(index, stage)
        if (index in seen or row.get("case") != case or row.get("stage") != stage
                or row.get("receipt") != digest({k: v for k, v in row.items() if k != "receipt"})
                or set(row["arms"]) != set(ARMS) or any(
                    r["trials"] != 60 or r["budget12"]["trials"] != 36 or
                    r["exact"] != (r["candidate"] and r["mechanism"]) for r in row["arms"].values())):
            raise ValueError("Recibo ajeno, alterado o repetido en CAL-034.")
        groups[case].append(row)
        seen.add(index)
    missing = sorted(set(range(planned))-seen)
    cases = {name: stratum(name, group) for name, group in groups.items()}
    verdict = (decision(cases) if not missing and stage == "evaluation" else
               dict(status="inconcluso", primary=None, relative=False, ready=False))
    return verdict | dict(stage=stage, complete=not missing, planned=planned, done=len(seen),
                          missing=missing, by_case=cases, alpha=statistics.ALPHA)
