"""Inferencia descriptiva por tramo. Admite cambiar semilla, réplicas y bloques."""

import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quant_backtest.bootstrap import (block_starts, check_window, effective_size, holm, observed,
                                      resample, tail_p)
from quant_backtest.reporting import _write_json


def analyze_window(group, series, length, draws, seed, histogram):
    start, end = group[0]["start"], group[0]["end"]
    n = len(series[group[0]["id"]])
    ordinal = check_window(start, end, n)
    starts = block_starts(n, length, draws, [seed, ordinal, length])
    rows = []
    maxima = np.full(draws, -np.inf)
    for offset in range(0, len(group), 32):
        batch = group[offset:offset+32]
        if any((r["start"], r["end"]) != (start, end) for r in batch):
            raise ValueError("no se pueden mezclar ventanas")
        pairs = np.stack([series[r["id"]] for r in batch], axis=1)
        if pairs.shape != (n, len(batch), 2):
            raise ValueError("trayectoria diaria desalineada")
        x, b = pairs[:, :, 0], pairs[:, :, 1]
        sims, center = resample(x, b, starts, length)
        actual = observed(x, b)
        neff = effective_size(x-b, length)
        null = sims["excess"] - center
        np.maximum(maxima, null.max(axis=1), out=maxima)
        for i, r in enumerate(batch):
            row = {k: r[k] for k in ("id", "variant", "strategy", "symbol", "interval", "scenario",
                                      "model", "fraction", "start", "end")}
            row.update(block=length, n_days=n, full_blocks=n//length, n_eff=neff[i],
                       p_raw=tail_p(null[:, i], actual["excess"][i]))
            for name, simulations in sims.items():
                values = simulations[:, i]
                valid = values[np.isfinite(values)]
                estimate = actual[name][i]
                row[name] = estimate
                row[name+"_valid"] = len(valid)
                quantiles = np.full(3, np.nan)
                if np.isfinite(estimate) and len(valid) >= .95 * draws:
                    quantiles = np.percentile(valid, [2.5, 50, 97.5])
                for label, quantile in zip(("lo", "median", "hi"), quantiles):
                    row[name+"_"+label] = quantile
                counts, edges = np.histogram(valid, bins=40)
                histogram.write(json.dumps(dict(id=r["id"], block=length, metric=name,
                                edges=edges.tolist(), counts=counts.tolist()), allow_nan=False) + "\n")
            rows.append(row)
    for row in rows:
        row["p_window_max"] = tail_p(maxima, row["excess"])
    best = max(r["excess"] for r in rows)
    test = dict(start=start, end=end, block=length, n_days=n, trials=len(rows),
                positive=sum(r["excess"] > 0 for r in rows), max_excess=best,
                p_global=tail_p(maxima, best), critical_95=np.percentile(maxima, 95))
    return rows, test


def analyze(source, output, draws=10000, seed=4003, blocks=(10, 5, 20)):
    if len(set(blocks)) != len(blocks) or not blocks:
        raise ValueError("se requieren longitudes únicas")
    groups = defaultdict(list)
    with (source / "experiments.jsonl").open(encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            groups[row["start"], row["end"]].append(row)
    rows = []
    tests = []
    with np.load(source / "daily.npz", allow_pickle=False) as series:
        ids = [r["id"] for group in groups.values() for r in group]
        if len(ids) != 1704 or len(set(ids)) != len(ids) or set(ids) != set(series.files) or len(groups) != 5:
            raise ValueError("se requiere la matriz completa de 0.4.0")
        arrays = dict(series)
    for (start, end), group in groups.items():
        for row in group:
            pairs = arrays[row["id"]]
            check_window(start, end, len(pairs))
            if not np.allclose(np.prod(1+pairs, axis=0)-1, [row["net_return"], row["benchmark_return"]],
                               rtol=0, atol=1e-11):
                raise ValueError("retornos diarios inconsistentes")
    output.mkdir(parents=True, exist_ok=False)
    with (output / "distributions.jsonl").open("w", encoding="utf-8", newline="\n") as histogram:
        for length in blocks:
            by_window = []
            for (start, end), group in groups.items():
                print("MBB", length, start, end, len(group), flush=True)
                estimates, test = analyze_window(group, arrays, length, draws, seed, histogram)
                for r in estimates:
                    r["p_adjusted"] = min(1., len(groups) * r["p_window_max"])
                rows.extend(estimates)
                by_window.append(test)
            for t, p in zip(by_window, holm([t["p_global"] for t in by_window])):
                t["p_holm"] = p
            tests.extend(by_window)
    pd.DataFrame(rows).to_csv(output / "intervals.csv", index=False, lineterminator="\n")
    pd.DataFrame(tests).to_csv(output / "multiple_testing.csv", index=False, lineterminator="\n")
    _write_json(output / "bootstrap.json", dict(seed=seed, draws=draws, blocks=list(blocks),
                numpy=np.__version__, method="paired non-circular moving blocks", trials=len(ids)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--draws", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=4003)
    parser.add_argument("--blocks", nargs="+", type=int, default=[10, 5, 20])
    analyze(**vars(parser.parse_args()))
