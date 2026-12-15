"""Reproducción offline, clasificación externa y atribución de EMA y Donchian."""
import argparse
import csv
import json
from datetime import date
from decimal import Decimal, localcontext
from hashlib import sha256
from itertools import product
from pathlib import Path

import numpy as np
import pandas as pd

from quant_backtest import __version__
from quant_backtest.datasets import Catalog, DatasetKey
from quant_backtest.diagnostics import event_counts, trade_sensitivity
from quant_backtest.engine import run_backtest
from quant_backtest.execution import ACCOUNTING_CONTEXT, ExecutionCosts
from quant_backtest.lab import _identifier, _offline, _summarize, read_plan
from quant_backtest.regimes import AXES, attribute, daily_labels
from quant_backtest.reporting import _write_json
from quant_backtest.strategies import create_strategy
from replay_040 import load_checked, benchmark, compare_prior, daily_returns

PLAN = Path("results/lab-0.3.0/plan.toml")
ARCHIVE = Path("results/study-0.4.0")
RULES = ("ema_crossover", "donchian")


def windows(catalog, plan):
    for r in csv.DictReader((catalog / "segments.csv").read_text().splitlines()):
        if r["interval"] in plan["intervals"]:
            key = DatasetKey(r["symbol"], r["interval"], date.fromisoformat(r["start"]), date.fromisoformat(r["end"]))
            if key.end > date(2022, 1, 1):
                raise ValueError("recorte fuera de la ampliación")
            yield r["cohort"], key, r["sha256"]
    for p, symbol, interval in product(plan["periods"], plan["symbols"], plan["intervals"]):
        yield "studied", DatasetKey(symbol, interval, p["start"], p["end"]), None


def study(catalog, output):
    plan = read_plan(PLAN)
    prior = {}
    for line in (ARCHIVE / "experiments.jsonl").read_bytes().splitlines():
        r = json.loads(line)
        if r["variant"] == "original" and r["strategy"] in RULES:
            prior[r["dataset_sha256"], r["strategy"], r["scenario"]] = r
    source = Catalog(Path("market-data"), fetch=_offline)
    capital, nominal = plan["initial_cash"], plan["order_notional"]
    rows, regimes, episodes, labels, paths = [], [], [], [], {}
    for cohort, key, expected in windows(catalog, plan):
        market = load_checked(source, key)
        if expected and market.sha256 != expected:
            raise ValueError("hash de mercado alterado")
        grid = daily_labels(market)
        stride = len(market.candles)//len(grid)
        for i, states in enumerate(grid):
            labels.append(dict(dataset_sha256=market.sha256, symbol=key.symbol, interval=key.interval,
                               date=market.candles[i*stride].timestamp.date(), **dict(zip(AXES, states))))
        for scenario, rates in plan["costs"].items():
            costs = ExecutionCosts(**rates)
            passive, total = benchmark(market, Decimal(".50"), costs, capital, nominal)
            for name in RULES:
                params = plan["strategies"][name]
                settings = dict(version=__version__, cohort=cohort, dataset_sha256=market.sha256, symbol=key.symbol,
                                interval=key.interval, start=str(key.start), end=str(key.end), days=len(grid),
                                scenario=scenario, strategy=name, parameters=json.dumps(params, sort_keys=True),
                                capital=str(capital), nominal=str(nominal), **rates)
                uid = _identifier(settings)
                result = run_backtest(market, create_strategy(name, params), initial_cash=capital,
                                      order_notional=nominal, costs=costs)
                metrics, curve = _summarize(result)
                row = dict(id=uid, **settings, **metrics, **event_counts(result))
                row.update(trade_sensitivity(result), benchmark=total, excess=metrics["net_return"]-total)
                if cohort == "studied":
                    old = prior.pop((market.sha256, name, scenario))
                    compare_prior(row, old)
                    row["prior_id"] = old["id"]
                if uid in paths:
                    raise ValueError("celda duplicada")
                paths[uid] = np.column_stack([daily_returns(curve[0]), passive])
                breakdown, periods = attribute(result, grid)
                for axis in AXES:
                    subset = [r for r in breakdown if r["axis"] == axis]
                    for k, target in (("net_return", "net_return"), ("trades", "total_trades"), ("costs", "total_costs")):
                        if abs(sum(r[k] for r in subset) - row[target]) > 1e-8:
                            raise ValueError("atribución inconsistente")
                for r in breakdown:
                    regimes.append({"id": uid, **settings, **r, "segment_days": len(grid)})
                episodes.extend(dict(id=uid, **r) for r in periods)
                rows.append(row)
    if prior:
        raise ValueError("faltan referencias anteriores")
    output.mkdir(parents=True, exist_ok=False)
    for filename, values in (("experiments", rows), ("regimes", regimes), ("episodes", episodes), ("labels", labels)):
        pd.DataFrame(values).to_csv(output / f"{filename}.csv", index=False, lineterminator="\n")
    np.savez(output / "daily.npz", **paths)
    files = (PLAN, Path("docs/protocolo-0.4.1.md"), catalog / "segments.csv", ARCHIVE / "experiments.jsonl",
             ARCHIVE / "tables/classification.csv")
    _write_json(output/"metadata.json", dict(version=__version__, numpy=np.__version__, pandas=pd.__version__,
                inputs={f.as_posix(): sha256(f.read_bytes()).hexdigest() for f in files}))
    print(len(rows), "experimentos")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("output", type=Path)
    with localcontext(ACCOUNTING_CONTEXT):
        study(**vars(parser.parse_args()))
