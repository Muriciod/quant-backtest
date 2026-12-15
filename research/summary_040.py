"""Tablas de auditoría y decisión del protocolo 0.4.0."""

import argparse
from collections import Counter
import json
from pathlib import Path

import pandas as pd

from quant_backtest.lab_report import LABELS, assess


def evidence(intervals):
    # Significación ajustada en L=10 y exceso medio positivo en las tres longitudes.
    primary = intervals[intervals.block == 10]
    positive = intervals.groupby("id").excess.min() > 0
    passed = primary[(primary.p_adjusted <= .05) & primary.id.isin(positive[positive].index)]
    return int((passed.groupby(["symbol", "interval"]).start.nunique() == 2).sum())


def classify(records, intervals, wf, params):
    base = [r for r in records if r["variant"] == "original" and r["scenario"] == "base"]
    for name in sorted({r["strategy"] for r in base}):
        decision, enough, valid = assess([r for r in base if r["strategy"] == name])
        v = pd.DataFrame(valid)
        ci = intervals[intervals.id.isin(v.id)]
        primary = ci[ci.block == 10]
        walk = wf[(wf.strategy == name) & (wf.scenario == "base")]
        perturb = params[(params.strategy == name) & (params.phase == "validation")]
        if len(v) != 8 or len(walk) != 8 or len(perturb) != 8 or len(ci) != 24:
            raise ValueError("faltan observaciones de validación")
        med = v.groupby("start").net_return.median()
        matched = evidence(ci)
        wf_median = walk.net_return.median()
        without = v.return_without_top3.median()
        yield dict(strategy=name, decision_030=decision, enough=enough,
                   h1=med["2024-01-01"], h2=med["2024-07-01"], base=v.net_return.median(),
                   stress=v.stress_return.median(), excess_matched=v.excess_matched.median(),
                   excess_passive=v.excess_return.median(), max_drawdown=v.max_drawdown.median(),
                   worst_drawdown=v.max_drawdown.max(), positive=int((v.net_return > 0).sum()),
                   btc=v[v.symbol == "BTC/USDT"].net_return.median(),
                   eth=v[v.symbol == "ETH/USDT"].net_return.median(),
                   hourly=v[v.interval == "1h"].net_return.median(),
                   four_hourly=v[v.interval == "4h"].net_return.median(),
                   non_bull=v[~v.sustained_uptrend].net_return.median(),
                   bull_cells=int(v.sustained_uptrend.sum()),
                   top3=v.top3_share.median(), without_top3=without,
                   repeat_worst_run=v.return_repeat_worst_run.median(),
                   perturbed=perturb.net_return.median(), parameter_delta=perturb.delta_return.median(),
                   parameter_sign_changes=int(((perturb.net_return > 0) != (perturb.fixed_return > 0)).sum()),
                   wf=wf_median, wf_stress=wf[(wf.strategy == name) & (wf.scenario == "stress")].net_return.median(),
                   n_eff=primary.n_eff.median(), min_p_raw=primary.p_raw.min(),
                   min_p_adjusted=primary.p_adjusted.min(), significant_pairs=matched,
                   candidate=decision == "Revisar" and matched > 0 and wf_median > 0 and without > 0)


def plot_intervals(intervals, path):
    """Dos paneles con la misma escala, uno por semestre, sin promediar mercados."""
    rows = intervals[(intervals.variant == "original") & (intervals.scenario == "base")
                     & (intervals.block == 10) & intervals.start.str.startswith("2024-")]
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="962" viewBox="0 0 1040 962">',
           '<rect width="100%" height="100%" fill="#fcfcfa"/>',
           '<g font-family="Segoe UI, Arial, sans-serif" fill="#132e46">',
           '<text x="32" y="45" font-size="25" font-weight="bold">Exceso diario frente a la compra pasiva</text>',
           '<text x="32" y="76" font-size="16">Estimación e intervalo marginal del 95 % en puntos básicos por día · Nominal fijo · Costos base</text>']
    for panel, (start, period) in enumerate(rows.groupby("start")):
        left = 279 + panel * 382
        def x(value):
            return left + 4 * (value + 50)
        svg.append(f'<text x="{left}" y="118" font-weight="bold">{panel+1}.º semestre de 2024</text>')
        for tick in range(-50, 31, 10):
            shade = "#64748b" if tick == 0 else "#dfe4e8"
            svg.append(f'<path d="M{x(tick)} 158 V886" stroke="{shade}"/>')
            svg.append(f'<text x="{x(tick)}" y="148" text-anchor="middle" font-size="13">{tick}</text>')
        for i, row in enumerate(period.sort_values(["strategy", "symbol", "interval"]).itertuples()):
            y = 176 + i * 30
            if panel == 0:
                if i % 4 == 0:
                    svg.append(f'<text x="32" y="{y+5}" font-weight="bold">{LABELS[row.strategy]}</text>')
                    svg.append(f'<path d="M32 {y-17} H1002" stroke="#dfe4e8"/>')
                svg.append(f'<text x="161" y="{y+5}">{row.symbol[:3]} · {row.interval}</text>')
            shade = "#007970" if row.excess > 0 else "#ae492d"
            lo, mid, hi = (x(v * 10000) for v in (row.excess_lo, row.excess, row.excess_hi))
            svg.append(f'<path d="M{lo:.2f} {y} H{hi:.2f}" stroke="{shade}" stroke-width="2"/>')
            svg.append(f'<circle cx="{mid:.2f}" cy="{y}" r="4.5" fill="{shade}"/>')
    svg.append('<text x="32" y="930" font-size="14">Bloques móviles de 10 días · 10.000 réplicas · La línea vertical oscura indica cero · Intervalos sin ajuste por multiplicidad</text></g></svg>')
    path.write_text("\n".join(svg), encoding="utf-8", newline="\n")


def summarize(source, stats, output):
    records = [json.loads(line) for line in (source / "experiments.jsonl").read_bytes().splitlines()]
    expected = dict(original=288, sizing=1152, walk_forward=144, perturbation=96, legacy=24)
    if Counter(r["variant"] for r in records) != expected:
        raise ValueError("registro incompleto")
    settings = json.loads((stats / "bootstrap.json").read_bytes())
    if settings["draws"] != 10000 or settings["seed"] != 4003 or sorted(settings["blocks"]) != [5, 10, 20]:
        raise ValueError("la decisión requiere el protocolo estadístico congelado")
    intervals = pd.read_csv(stats / "intervals.csv", engine="python")
    data = pd.DataFrame(records)
    if (not data.id.is_unique or set(intervals.id) != set(data.id)
            or intervals.duplicated(["id", "block"]).any()
            or intervals.groupby("block").size().to_dict() != {5: 1704, 10: 1704, 20: 1704}):
        raise ValueError("intervalos incompletos")
    fixed = data[data.variant == "original"]
    ref = fixed.set_index("origin_id")
    data["fixed_id"] = data.origin_id.map(ref.id)
    data["fixed_return"] = data.origin_id.map(ref.net_return)
    data["delta_return"] = data.net_return - data.fixed_return
    data["fixed_rejections"] = data.origin_id.map(ref.rejections)
    data["delta_drawdown"] = data.max_drawdown - data.origin_id.map(ref.max_drawdown)
    data["parameters"] = data.parameters.map(lambda p: json.dumps(p, sort_keys=True))
    columns = "id origin_id strategy symbol interval start end phase scenario model fraction variant".split()
    perf = "net_return max_drawdown total_trades mean_weight market_exposure total_costs rejections".split()
    paired = "fixed_id fixed_return fixed_rejections delta_return delta_drawdown".split()
    wf = data[data.variant == "walk_forward"].copy()
    train = fixed.set_index("id")
    for field in ("net_return", "max_drawdown", "total_trades", "rejections"):
        wf["train_" + field] = wf.train_id.map(train[field])
    if (not (wf.start == wf.train_end).all() or not (wf.train_id.map(train.end) == wf.start).all()
            or not (wf.train_id.map(train.dataset_sha256) == wf.train_sha256).all()
            or not (wf.train_id.map(train.start) == wf.train_start).all()
            or any(not (wf.train_id.map(train[k]) == wf[k]).all() for k in
                   ("strategy", "scenario", "symbol", "interval"))):
        raise ValueError("desarrollo no emparejado")
    params = data[data.variant == "perturbation"]
    sizes = data[data.variant.isin(["original", "sizing"])]
    audits = "decisions hold_signals entry_signals exit_signals entry_intents submitted submitted_buys fills expired rejections repeat_rejections first_rejection_utc first_rejection_cash blocked_bars bars fills_after_rejection filtered_rejections filtered_return_delta ledger_error".split()
    sensitivity = "wins losses flat_trades average_win average_loss trade_p5 trade_p25 trade_p50 trade_p75 trade_p95 longest_loss_streak worst_loss_run return_repeat_worst_run max_recovery_hours unrecovered_hours unrealized_pnl".split()
    for k in (1, 3, 5, 10):
        sensitivity.extend([f"top{k}_share", f"return_without_top{k}"])
    groups = []
    for scope, frame in (("all", sizes), ("blocked", sizes[sizes.fixed_rejections > 0]),
                         ("unblocked", sizes[sizes.fixed_rejections == 0]),
                         ("validation_base", sizes[(sizes.phase == "validation") & (sizes.scenario == "base")])):
        for (model, fraction), sample in frame.groupby(["model", "fraction"]):
            groups.append(dict(scope=scope, model=model, fraction=fraction, cells=len(sample),
                               affected=(sample.rejections > 0).sum(), rejected=sample.rejections.sum(),
                               **sample[perf[:-1]+["delta_return", "delta_drawdown"]].median().to_dict()))
    tables = {
        "audit": fixed[columns + audits],
        "concentration": data[columns + perf + sensitivity],
        "sizing": sizes[columns + perf + paired + ["ledger_error"]],
        "sizing_summary": pd.DataFrame(groups),
        "parameters": params[columns + ["parameters"] + perf + paired],
        "walk_forward": wf[columns + perf + paired + ["parameters", "warmup_bars", "dataset_sha256"]
                            + [k for k in wf if k.startswith("train_")]],
        "classification": pd.DataFrame(classify(records, intervals, wf, params)),
    }
    output.mkdir(parents=True, exist_ok=False)
    for name, table in tables.items():
        table.to_csv(output / (name + ".csv"), index=False, lineterminator="\n")
    plot_intervals(intervals, output / "excess.svg")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--stats", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    summarize(**vars(parser.parse_args()))
