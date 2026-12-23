"""CAL-033. La verdad se conserva fuera de las tres búsquedas sobre prefijos."""
from collections import Counter
import time

import numpy as np

from ..config import digest
from ..diagnosis import contract, engine, experiment, panels
from ..multi import composer, search
from ..multi.campaign import Prices
from ..multi.contract import windows
from ..multi.data import aggregate

CASES = (*panels.STRONG, "hidden", "redundant", "decay", "weak", *panels.NULLS, "stress",
         "sequential", "unknown", "spurious")
PAIRS = ("flow", "ema", "donchian", "breakout", "pullback", "sweep", "fvg", "reversion")
ARMS = ("0.32.0", "0.33.0", "human")


def market(index, evaluation=False):
    case = CASES[index]
    law = "evaluation" if evaluation else "development"
    seed = (3309000 if evaluation else 3301000) + index
    if case in panels.CASES:
        return panels.generate(case, seed, law)
    frames, truth = panels.generate("both", seed, law)
    frame = frames[60]
    pulse = truth.direction
    prior = np.zeros_like(pulse, dtype=bool)
    prior[1:] = frame["quote"][:-1] > 4e6
    if case == "spurious":
        side = pulse.copy()
        side[windows("demo", 0)[-1][0]-6:] = 0
    else:
        side = pulse * np.where(prior, 1, 0 if case == "sequential" else -1)
    # Sustituir solo la deriva plantada. El resto del ruido y calendario es idéntico.
    original = frame["close"]/frame["open"]
    adjusted = original.copy()
    for lag in range(2, 6):
        adjusted[lag:] += (side-pulse)[:-lag]*.0038
    close = frame["close"]*np.cumprod(adjusted/original, axis=0)
    frame["mark_close"] = close*(1+pulse*.0008)
    frame["close"] = close
    for prefix in ("", "mark_"):
        c = frame[prefix+"close"]
        o = np.vstack([np.full(5, 100.), c[:-1]])
        frame[prefix+"open"] = o
        frame[prefix+"high"] = np.maximum(o, c)*1.0006
        frame[prefix+"low"] = np.minimum(o, c)*.9994
    frame["volume"] = 2*frame["quote"]/(frame["open"]+close)
    frame["buy"] = frame["volume"]*(.5+.3*pulse)
    frame["funding_mark"][::8] = frame["mark_open"][::8]
    frames[240] = aggregate(frame, 4)
    return frames, panels.Truth(side, 10000*((1+.0038*side)**4-1), None)


def agenda(arm):
    base = composer.baseline()
    families = composer.G["families"] if arm == "0.33.0" else ("ema", "donchian", "reversion", "flow")
    pairs = PAIRS if arm == "0.33.0" else ("flow",)
    return [composer.compose(base, family=f) for f in families] + [
        composer.compose(base, family=f, confirm=["volume"]) for f in pairs]


def select(frames, fold, arm, seed):
    if arm == "0.32.0":
        return engine.select(frames, "demo", fold, arm, seed, (12, 8))
    engine.validate(frames, windows("demo", fold)[-1][0])
    stats, rows = Counter(), []
    panel = composer.Panel(frames)
    for i, rule in enumerate(agenda(arm)):
        result = search.internal(panel, {"design": "demo"}, fold, rule, stats)
        rows.append(engine.compact(result, i))
    return dict(chosen=search.selected(rows), trials=rows, batches=[dict(size=len(rows), sha=digest(rows))],
                stats=dict(done=len(rows), proposed=len(rows), eligible=sum(r["eligible"] for r in rows)))


def run(index, evaluation=False, freeze=None):
    contract.read_recipe()
    frames, truth = market(index, evaluation)
    prices = Prices({}, frames)
    blind, timings = {}, {}
    for arm in ARMS:
        start = time.perf_counter()
        blind[arm] = [select(prices.prefix(windows("demo", k)[-1][0]).frames, k, arm,
                             (13309000 if evaluation else 13301000)+index) for k in range(3)]
        timings[arm] = time.perf_counter()-start
    choices = {a: [r["chosen"] for r in runs] for a, runs in blind.items()}
    seal = digest(choices)
    if freeze:
        freeze(seal)
    judged = experiment.judge(prices, truth, blind, "demo", trace=False)
    if judged["frozen"] != seal:
        raise ValueError("La selección cambió al medir.")
    summary = {}
    for arm, result in judged["engines"].items():
        overlaps = []
        for k, fold in enumerate(result["folds"]):
            match = fold["agreement"]
            winner = fold["choice"]
            if truth.rule is None and winner and winner["rule"]["step"] == 60:
                start, stop = windows("demo", k)[-1]
                panel = composer.Panel(prices.prefix(stop).frames)
                prediction = composer.signals(panel, winner["rule"], start, stop)[0]
                actual = truth.direction[start:stop].copy()
                actual[-composer.G["purge_hours"]:] = 0
                match = experiment.agreement(actual, prediction)
            overlaps.append(match)
        summary[arm] = dict(exact=result["success"], candidate=result["candidate"], agreement=overlaps,
            functional=all(x is not None and x >= .8 for x in overlaps), net=result["mean"],
            injected=result["injected"]["success"] if result["injected"] else None,
            adverse=result["adverse"], trials=result["done"], seconds=timings[arm])
    deltas = []
    for fold in blind["0.33.0"]:
        trials = fold["trials"]
        single = {r["rule"]["family"]: r["net"] for r in trials if not r["rule"]["confirm"]}
        deltas.append({r["rule"]["family"]: r["net"]-single[r["rule"]["family"]]
                       for r in trials if r["rule"]["confirm"]})
    causal = judged["control"]["causal"]
    return dict(case=CASES[index], arms=summary, seal=seal, oracle=judged["control"]["oracle"]["profitable"],
                causal=causal["viable"] if causal else None, incremental=deltas, calls=0), judged
