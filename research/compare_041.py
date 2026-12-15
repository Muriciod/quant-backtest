"""Tablas de síntesis, contraste exploratorio y clasificación bajo las reglas heredadas."""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from inference_040 import analyze_window
from quant_backtest.bootstrap import holm
from study_041 import ARCHIVE, RULES


def report(root):
    data = pd.read_csv(root / "market/experiments.csv")
    regimes = pd.read_csv(root / "market/regimes.csv")
    if (set(data.strategy) != set(RULES) or len(data) != 732 or not data.id.is_unique
            or set(data.id) != set(regimes.id) or (data.end > "2025-01-01").any()):
        raise ValueError("la matriz publicada está incompleta o fuera del corte")
    out = root / "summary"
    out.mkdir(exist_ok=False)
    dimensions = ["cohort", "strategy", "scenario"]
    summary = []
    for scope, frame in [("all", data), ("90d", data[data.days >= 90])]:
        for keys, group in frame.groupby(dimensions):
            summary.append(dict(zip(dimensions, keys)) | dict(scope=scope, n=len(group),
                positive=(group.net_return>0).sum(), sufficient=(group.total_trades>=30).sum(),
                net_return=group.net_return.median(), excess=group.excess.median(),
                outperform=(group.excess>0).sum(), without_top3=group.return_without_top3.median(),
                max_drawdown=group.max_drawdown.median(), trades=group.total_trades.sum(),
                mean_days=group.days.mean()))
    aggregate = []
    dims = dimensions + ["axis", "regime"]
    for keys, g in regimes.groupby(dims):
        total_loss = g.losses.sum()
        aggregate.append(dict(zip(dims, keys)) | dict(
            cells=len(g), days=g.days.sum(), pnl=g.pnl.sum(), median_return_contribution=g.net_return.median(),
            mean_daily=np.average(g.mean_daily, weights=g.days), median_sharpe=g.sharpe.dropna().median(),
            sharpe_count=g.sharpe.count(), profit_factor=g.gains.sum()/total_loss if total_loss else None,
            max_drawdown=g.max_drawdown.max(), trades=g.trades.sum(), exposure=np.average(g.exposure, weights=g.days),
            costs=g.costs.sum()))
    previous = pd.read_csv(ARCHIVE / "tables/classification.csv")
    rules = previous[previous.strategy.isin(RULES)].copy()
    if len(rules) != 2 or rules.candidate.any():
        raise ValueError("revisar las condiciones de admisión del protocolo previo")
    rules["decision_041"] = rules.decision_030.map({"Inconclusa": "Evidencia insuficiente",
                                                   "Descarte provisional": "Descarte provisional"})
    # Complemento descriptivo sobre todas las ventanas nuevas de al menos 90 días.
    extra = data[(data.days>=90) & (data.cohort!="studied")].copy()
    extra = extra.assign(variant="extension", model="fixed", fraction="")
    groups = extra.groupby(["start","end"])
    estimates, tests = [], []
    with np.load(root/"market/daily.npz") as series, (out/"histograms.jsonl").open(
            "w", encoding="utf-8", newline="\n") as hist:
        for length in (10,5,20):
            family = []
            for _, group in groups:
                rows, test = analyze_window(group.to_dict("records"), series, length, 10000, 4003, hist)
                for row in rows:
                    row["p_adjusted"] = min(1., len(groups)*row["p_window_max"])
                estimates.extend(rows)
                family.append(test)
            for test, p in zip(family, holm([t["p_global"] for t in family])):
                test["p_holm"] = p
            tests.extend(family)
    for name, rows in (("comparison", summary), ("by_regime", aggregate), ("decisions", rules),
                       ("intervals", estimates), ("multiple", tests)):
        pd.DataFrame(rows).to_csv(out/f"{name}.csv", index=False, lineterminator="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    report(parser.parse_args().root)
