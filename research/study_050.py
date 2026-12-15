"""Estudio emparejado sobre ZIP ya auditados. No ejecuta estrategias."""
import argparse
import csv
from datetime import date, timedelta
from hashlib import sha256
import json
from pathlib import Path
import platform

import numpy as np
import pandas as pd

from quant_backtest import __version__
from quant_backtest.data import load_market
from quant_backtest.engine import RESEARCH_END
from quant_backtest.flow_events import RATES, outcome, select
from quant_backtest.flow_inference import SCENARIOS, YEARS, decision, intervals
from quant_backtest.order_flow import measure
from quant_backtest.regimes import daily_labels
from quant_backtest.reporting import _write_json

PLAN = Path("docs/protocolo-0.5.0.md")
PRIMARY = ["base_bp", "excess_bp"]


def detail(bar, flow):
    return dict(signal_bar=bar.timestamp.isoformat(), observed=(bar.timestamp+timedelta(minutes=15)).isoformat(),
                buy=str(flow.buy), sell=str(flow.sell), delta=str(flow.delta), cvd=str(flow.cvd),
                imbalance=str(flow.imbalance), relative_volume=str(flow.relative_volume),
                displacement=str(flow.displacement), trades=bar.number_of_trades)


def extract(inputs):
    previous = {}
    for segment in csv.DictReader((inputs/"segments.csv").read_text(encoding="utf-8").splitlines()):
        start = date.fromisoformat(segment["start"])
        end = date.fromisoformat(segment["end"])
        symbol = segment["symbol"]
        if (not date(2017,8,1) <= start < end <= RESEARCH_END.date()
                or start < previous.get(symbol, start) or symbol not in {"BTC/USDT","ETH/USDT"}):
            raise ValueError("segmento inválido o reservado")
        previous[symbol] = end
        path = inputs/segment["file"]
        if path.name != f"{symbol.replace('/', '')}_{start}_{end}.csv" or path.parent != inputs:
            raise ValueError("ruta de segmento inválida")
        market = load_market(path, symbol, "15m")
        bars = market.candles
        if (market.sha256 != segment["sha256"] or bars[0].timestamp.date()!=start
                or len(bars)!=(end-start).days*96 or len(bars)!=int(segment["bars"])):
            raise ValueError("hash o rango incorrectos")
        labels = daily_labels(market)
        features = list(measure(bars))
        for e in select(bars, features, labels):
            i = e.index
            bar = bars[i]
            trend, vol, _ = labels[i//96]
            row = dict(symbol=symbol, year=bar.timestamp.year, status=e.status, trend=trend, volatility=vol,
                       dataset=market.sha256, **detail(bar,features[i]))
            if e.status in ("matched", "unmatched"):
                row.update(outcome(bars,i))
            if e.control is not None:
                j = e.control
                base = detail(bars[j],features[j]) | outcome(bars,j)
                row.update({"control_"+k:v for k,v in base.items()})
                row["excess_bp"] = row["base_bp"] - base["base_bp"]
                row["lag_hours"] = (i-j)/4
            yield row


def summary(data):
    return dict(pairs=len(data), gross_bp=data.gross_bp.mean(), base_bp=data.base_bp.mean(),
                stress_bp=data.stress_bp.mean(), control_base_bp=data.control_base_bp.mean(),
                excess_bp=data.excess_bp.mean(), gross_positive=(data.gross_bp>0).mean(),
                net_positive=(data.base_bp>0).mean(), median_net_bp=data.base_bp.median(),
                mean_lag_hours=data.lag_hours.mean())


def analyze(events, calibrated):
    pairs = events[events.status=="matched"]
    primary = pairs[pairs.year.isin(YEARS)]
    annual = primary.groupby("year")[PRIMARY+["stress_bp"]].mean().reindex(YEARS)
    cells = primary.groupby(["year","symbol"]).size().unstack(fill_value=0).reindex(
        index=YEARS,columns=["BTC/USDT","ETH/USDT"],fill_value=0)
    enough = bool((cells.sum(axis=1)>=420).all() and (cells>=100).all().all())
    stats = dict(calibrated=calibrated, sample_ok=enough, decision="insufficient",
                 min_annual=int(cells.sum(axis=1).min()), min_per_asset=int(cells.min().min()),
                 primary_pairs=len(primary), descriptive_2017=len(pairs)-len(primary))
    stats["missing_years"] = [int(y) for y in annual.index[annual.base_bp.isna()]]
    stats["annual_inference_available"] = not stats["missing_years"]
    stats["pooled_descriptive"] = summary(primary)
    if annual.notna().all().all():
        mean, low, high = intervals(annual[PRIMARY].to_numpy())
        positive = bool((primary.groupby("symbol").base_bp.mean() > 0).all())
        stress = float(annual.stress_bp.mean())
        stats["decision"] = decision(mean=mean, lower=low, upper=high, assets_positive=positive,
                                     stress=stress, sample_ok=enough, calibrated=calibrated)
        stats.update(annual_gross_bp=float(primary.groupby("year").gross_bp.mean().mean()),
                     annual_stress_bp=stress, positive_assets=positive)
        for i, key in enumerate(PRIMARY):
            stats[key] = dict(mean=float(mean[i]), low=float(low[i]), high=float(high[i]))
    summaries = []
    for dims in (["year"], ["year","symbol"], ["symbol"], ["trend"], ["volatility"], ["trend","volatility"]):
        subset = pairs if "year" in dims else primary
        for keys, frame in subset.groupby(dims):
            if not isinstance(keys, tuple):
                keys = (keys,)
            summaries.append({"scope":"+".join(dims), **dict(zip(dims,keys)), **summary(frame)})
    return stats, pd.DataFrame(summaries)


def run(root):
    calibration = json.loads((root/"calibration.json").read_bytes())
    if (sha256(PLAN.read_bytes()).hexdigest() != calibration["protocol"]
            or [s["scenario"] for s in calibration["scenarios"]] != list(SCENARIOS)
            or calibration["passed"] != all(s["passed"] for s in calibration["scenarios"])):
        raise ValueError("calibración incompleta o protocolo modificado")
    output = root/"events"
    output.mkdir(exist_ok=False)
    inputs = root/"inputs"
    events = pd.DataFrame(extract(inputs))
    counts = events.groupby(["year","symbol","status"]).size().unstack(fill_value=0).reindex(
        index=pd.MultiIndex.from_product([range(2017,2025), ["BTC/USDT", "ETH/USDT"]], names=["year","symbol"]),
        columns=["warmup","censored","overlap","unmatched","matched"], fill_value=0)
    result, summaries = analyze(events, calibration["passed"])
    events.to_csv(output/"signals.csv", index=False, lineterminator="\n")
    counts.to_csv(output/"counts.csv", lineterminator="\n")
    summaries.to_csv(output/"comparison.csv", index=False, lineterminator="\n")
    _write_json(output/"result.json", result)
    _write_json(output/"metadata.json",dict(version=__version__, python=platform.python_version(),
                numpy=np.__version__, pandas=pd.__version__, costs=RATES, protocol=calibration["protocol"],
                inputs={p.name:sha256(p.read_bytes()).hexdigest() for p in
                        (inputs/"segments.csv", inputs/"issues.csv", inputs/"sources.csv", root/"calibration.json")}))
    print(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    run(parser.parse_args().root)
