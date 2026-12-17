"""Calibración sintética registrada en ASD-01. Sin ruta de entrada de mercado."""
import argparse
from collections import defaultdict
from datetime import UTC, datetime
from hashlib import sha256
import json
from math import sqrt
import multiprocessing as mp
from pathlib import Path
from statistics import fmean, stdev
from time import monotonic
import zlib

import psutil

from quant_terminal.discovery.config import SCENARIOS, PROTOCOL, canonical, digest, experiment
from quant_terminal.discovery.journal import location
from quant_terminal.discovery.resources import MIB, hardware
from quant_terminal.discovery.workers import initialize

NULLS = SCENARIOS[:4]
DESIGN = tuple((name, seed) for seed in range(270100,270132) for name in SCENARIOS)
CPU = 3600
DISK = 256*MIB


def coverage(days, seed, scenario, fold):
    import numpy as np
    from quant_backtest.bootstrap import block_starts, resample
    if len(days) != 8 or scenario not in NULLS or fold not in range(3):
        raise ValueError("El diagnóstico necesita un único exterior nulo de ocho días.")
    series = np.asarray(days).reshape(8,1)
    starts = block_starts(8, 2, 199, [seed, SCENARIOS.index(scenario), fold, 270])
    draws, _ = resample(series, np.zeros_like(series), starts, 2)
    return np.percentile(draws["mean"], [5,95]).tolist()


def wilson(hits, n):
    from scipy.stats import binomtest
    interval = binomtest(hits, n).proportion_ci(.95, method="wilson")
    return [float(interval.low), float(interval.high)]


def compact(row):
    periods = []
    for w in row["windows"]:
        periods.append(dict(bounds=w["bounds"], fit=w["fit"], metrics=w["metrics"],
                            prediction=w["prediction"], adverse=w["stress"]["metrics"],
                            gross_days=w["gross_days"],
                            passive={k:b["metrics"] for k,b in w["benchmarks"].items()}))
    return row | dict(windows=periods, sha=digest(row))


def trajectory(scenario, seed):
    from quant_terminal.discovery.data import prepare
    from quant_terminal.discovery.evaluation import CANDIDATE, classify, external, internal, select
    from quant_terminal.discovery.models import grid
    spec = experiment(dict(scenario=scenario, seed=seed))
    panel = prepare(spec, None)
    results = dict(scenario=scenario, config=spec, seed=seed, hashes=panel.hashes,
                   clock=panel.clock, cuts=[])
    for fold in range(3):
        rows = [compact(internal(panel, fold, r)) for r in grid(spec)]
        rule = select(rows)
        number = rule["number"] if rule else None
        outside = compact(external(panel, fold, rule))
        state = classify(rows[number-1], outside) if number else "Efectivo"
        days = outside["windows"][0]["gross_days"]
        bounds = coverage(days, seed, scenario, fold) if scenario in NULLS else None
        results["cuts"].append(dict(fold=fold, rows=rows, outside=outside, interval=bounds, chosen=number,
                                    eligible=sum(r["eligible"] for r in rows), state=state,
                                    hit=state == CANDIDATE, net=outside["metrics"]["net"]))
    return results


def summary(paths):
    if len({r["scenario"] for r in paths}) != 1 or any(len(r["cuts"]) != 3 for r in paths):
        raise ValueError("Cada escenario necesita sus propias trayectorias completas.")
    scenario = paths[0]["scenario"]
    cuts = [r["cuts"] for r in paths]
    hits = [sum(c["hit"] for c in run) for run in cuts]
    n = len(paths)
    totals = dict(scenario=scenario, paths=n, hits=sum(hits), any=sum(i>0 for i in hits),
                  all=sum(i==3 for i in hits), cash=sum(c["chosen"] is None for run in cuts for c in run),
                  positive=sum(c["net"] > 0 for run in cuts for c in run),
                  eligible=sum(c["eligible"] for run in cuts for c in run),
                  stable=sum(run[0]["chosen"] is not None and len({c["chosen"] for c in run}) == 1
                             for run in cuts))
    for name in ("any", "all"):
        totals[name+"_ci"] = wilson(totals[name], n)
    if scenario in NULLS:
        coverage_rates = [fmean(c["interval"][0] <= 0 <= c["interval"][1] for c in run) for run in cuts]
        totals.update(coverage=fmean(coverage_rates), coverage_se=stdev(coverage_rates)/sqrt(n) if n>1 else None)
    return totals


def _evaluate(job):
    try:
        return job, zlib.compress(canonical(trajectory(*job)).encode(), 3), None
    except Exception as exc:
        return job, None, type(exc).__name__+" "+str(exc)[:160]


def _analysis(paths):
    groups = defaultdict(list)
    for path in paths:
        groups[path["scenario"]].append({k:path[k] for k in ("scenario", "cuts")})
    return [summary(groups[name]) for name in SCENARIOS if groups[name]]


def inspect(root, checksums=None):
    for name, seed in DESIGN:
        path = root/f"{name}-{seed}.json.zlib"
        if path.is_file():
            data = path.read_bytes()
            if checksums is not None and checksums.get(f"{name}-{seed}") != sha256(data).hexdigest():
                raise ValueError("Cambió una trayectoria.")
            study = json.loads(zlib.decompress(data))
            if study["scenario"] != name or study["seed"] != seed:
                raise ValueError("Trayectoria mal identificada.")
            if len(study["cuts"]) != 3:
                raise ValueError("Falta un corte exterior.")
            for fold, cut in enumerate(study["cuts"]):
                rows = cut.pop("rows")
                outside = cut.pop("outside")
                if (cut["fold"] != fold or len(rows) != 16 or any(row["fold"] != fold or row["stage"] != "internal"
                                            or row["rule"]["number"] != i for i,row in enumerate(rows, 1))
                        or outside["fold"] != fold or outside["stage"] != "external"):
                    raise ValueError("Falta una configuración o un corte.")
                rivals = sorted((row for row in rows if row["eligible"]),
                                key=lambda r: (-r["score"], r["rule"]["complexity"], r["rule"]["number"]))
                best = rivals[0] if rivals else None
                if ((best["rule"] if best else None) != outside["rule"]
                        or (best["rule"]["number"] if best else None) != cut["chosen"]
                        or bool(best and best["passes"] and outside["passes"]) != cut["hit"]):
                    raise ValueError("Diferencia en el recuento independiente.")
            yield study
        elif checksums is not None and f"{name}-{seed}" in checksums:
            raise ValueError("Falta una trayectoria registrada.")


def run(root):
    root = location(root)
    hw = hardware(root)
    if hw["available"] < 3072 or hw["free"] < 1024 or hw["physical"] < 4:
        raise ValueError("Capacidad insuficiente para la calibración registrada.")
    start = monotonic()
    parent = psutil.Process()
    root.mkdir(parents=True, exist_ok=False)
    manifest = dict(design=DESIGN, protocol=PROTOCOL, script=sha256(Path(__file__).read_bytes()).hexdigest(),
                    started=datetime.now(UTC).isoformat(), workers=3, threads=1, versions=initialize(),
                    cpu_limit=CPU, disk_limit=DISK, hardware=hw)
    (root/"design.json").write_text(canonical(manifest), encoding="utf8")
    spent, checksums, failures = {}, {}, {}
    peak = done = 0
    reason = "interrumpida"
    used = (root/"design.json").stat().st_size
    try:
        with mp.get_context("spawn").Pool(3, initializer=initialize, initargs=(1, True)) as pool:
            results = pool.imap_unordered(_evaluate, DESIGN)
            while done < len(DESIGN):
                rss = 0
                for proc in [parent, *parent.children()]:
                    with proc.oneshot():
                        t = proc.cpu_times()
                        rss += proc.memory_info().rss
                        spent[proc.pid] = t.user+t.system
                peak = max(peak, rss)
                if (sum(spent.values()) >= CPU-20 or monotonic()-start > CPU or used > DISK-2*MIB
                        or psutil.virtual_memory().available < 512*MIB):
                    reason = "límite de recursos"
                    break
                try:
                    (name, seed), data, error = results.next(.5)
                except mp.TimeoutError:
                    continue
                key = f"{name}-{seed}"
                if error:
                    failures[key] = error
                    (root/(key+".error")).write_text(error, encoding="utf8")
                else:
                    if len(data) > MIB:
                        reason = "límite por trayectoria"
                        break
                    path = root/(key+".json.zlib")
                    with path.open("xb") as output:
                        output.write(data)
                    used += len(data)
                    checksums[key] = sha256(data).hexdigest()
                done += 1
                if done % 16 == 0:
                    print(f"{done}/{len(DESIGN)} · {sum(spent.values()):.1f} s CPU · {used/MIB:.2f} MiB", flush=True)
            else:
                reason = "completa" if not failures else "con fallos"
    finally:
        t = parent.cpu_times()
        spent[parent.pid] = t.user+t.system
        receipt = dict(done=done, failures=failures, state=reason, peak=peak, sha=checksums,
                       finished=datetime.now(UTC).isoformat(), cpu=sum(spent.values()), wall=monotonic()-start)
        (root/"receipt.json").write_text(canonical(receipt), encoding="utf8")
    rows = _analysis(inspect(root, checksums))
    receipt.pop("sha")
    t = parent.cpu_times()
    spent[parent.pid] = t.user+t.system
    report = receipt | dict(cpu=sum(spent.values()), wall=monotonic()-start,
                            digest=digest(checksums), scenarios=rows)
    (root/"summary.json").write_text(canonical(report), encoding="utf8")
    print(canonical(report))
    if reason != "completa" or len(checksums) != len(DESIGN):
        raise SystemExit("Calibración incompleta. Revisar el registro sin reemplazar trayectorias.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    run(parser.parse_args().output)
