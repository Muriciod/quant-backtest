"""Registro reproducible, agenda de eventos y decisión sin medir retornos."""
import argparse
from collections import Counter
from datetime import date
from hashlib import sha256
from pathlib import Path
import platform

import numpy as np
import pandas as pd

from quant_backtest import __version__
from quant_backtest.feasibility import DATA_FIELDS, economics, freeze, screen
from quant_backtest.feasibility_events import detect
from quant_backtest.feasibility_power import assess_power, passes, schedule
from quant_backtest.reporting import _write_json

INPUT = Path("results/order-flow-0.5.0/inputs")
PROTOCOL = Path("docs/protocolo-0.6.0.md")
REGISTRY = Path("research/hypotheses")
SOURCE_ROOT = Path("market-data/raw/binance-spot/monthly")


def scan(config, segments):
    fields = DATA_FIELDS[config["signal"]["kind"]]
    coverage, events = Counter(), []
    start,end = (date.fromisoformat(config["period"][k]) for k in ("start","end"))
    previous = {}
    for row in segments.itertuples():
        first, stop = date.fromisoformat(row.start), date.fromisoformat(row.end)
        if not first < stop <= date(2025,1,1) or first < previous.get(row.symbol,first):
            raise ValueError("manifiesto reservado o discontinuidad mal declarada")
        previous[row.symbol] = stop
        if stop <= start or first >= end:
            continue
        path = INPUT/row.file
        name = f"{row.symbol.replace('/', '')}_{first}_{stop}.csv"
        if path.parent != INPUT or path.name != name or sha256(path.read_bytes()).hexdigest()!=row.sha256:
            raise ValueError("archivo fuera del manifiesto")
        frame = pd.read_csv(path,usecols=sorted(fields))
        frame.timestamp = pd.to_datetime(frame.timestamp,utc=True)
        if (len(frame)!=row.bars or frame.timestamp.iloc[0].date()!=first
                or (frame.timestamp.iloc[-1]+pd.Timedelta(minutes=15)).date()!=stop):
            raise ValueError("recorte distinto del manifiesto")
        eligible = frame[(frame.timestamp>=pd.Timestamp(start,tz="UTC")) &
                         (frame.timestamp<pd.Timestamp(end,tz="UTC"))]
        for year,n in eligible.timestamp.dt.year.value_counts().items():
            coverage[year,row.symbol] += n
        for event in detect(frame,config):
            events.append(dict(symbol=row.symbol, dataset_sha256=row.sha256, **event))
    return coverage, events


def evaluate(config, digest, segments, assets, output):
    start,end = (date.fromisoformat(config["period"][k]) for k in ("start","end"))
    threshold = config["approval"]
    required = config["data"]["minimum_assets"]
    needs_universe = config["data"]["point_in_time_universe"]
    available = assets[config["data"]["interval"]]
    complete = len(available)>=required and not needs_universe
    notes = []
    if needs_universe:
        notes.append("Falta membresía contemporánea con altas, bajas y precios o tratamiento de salida.")
    if len(available)<required:
        notes.append(f"Series brutas verificadas en caché {len(available)} de {required} requeridas.")
    economics_rows = {k:economics(v,config["minimum_net_edge_bp"]) for k,v in config["costs"].items()}
    result = dict(id=config["id"],version=config["version"],sha256=digest, classification="LIMITADA",
                  assets=len(available), available_symbols=available, required_assets=required,
                  economic=economics_rows, pairs=None, years=None, quarters=None, mde_bp=None, worst_power=None,
                  required_pairs=None, sample_ok=None, calibrated=None, notes=notes)
    if not complete:
        return result
    coverage, events = scan(config,segments)
    statuses = Counter((e["signal"].year,e["symbol"],e["status"]) for e in events)
    annual = []
    for (year,symbol), bars in sorted(coverage.items()):
        counts = {s:statuses[year,symbol,s] for s in ("matched","unmatched","overlap","censored")}
        total = sum(counts.values())
        annual.append(dict(year=year,symbol=symbol,bars=bars,signals=total,signals_per_1000=1000*total/bars,**counts))
    pairs = [e for e in events if e["status"]=="matched"]
    daily = Counter(e["signal"].date() for e in pairs)
    per_asset = Counter(e["symbol"] for e in pairs)
    years = len({day.year for day in daily})
    weeks = len({d.isocalendar()[:2] for d in daily})
    profile = schedule(daily,start,end)
    quarters = sum(r["pairs"]>0 for r in profile)
    opportunity = len(pairs)+sum(e["status"]=="unmatched" for e in events)
    match_rate = len(pairs)/opportunity if opportunity else 0.
    sample_ok = (years>=threshold["min_years"] and quarters>=threshold["min_quarters"]
                 and sum(n>=threshold["min_pairs_per_asset"] for n in per_asset.values())>=required
                 and match_rate>=threshold["min_match_rate"])
    stats, sizes, n_required = assess_power(profile,config)
    calibrated = passes(stats,threshold)
    result.update(classification=screen(complete,sample_ok,calibrated), pairs=len(pairs), years=years,
                  quarters=quarters, weeks=weeks, days=len(daily), match_rate=match_rate,
                  signals=len(events), unmatchable=sum(e["status"]=="unmatched" for e in events),
                  overlaps=sum(e["status"]=="overlap" for e in events),
                  censored=sum(e["status"]=="censored" for e in events),
                  observed_pairs_by_asset=dict(sorted(per_asset.items())),
                  sample_ok=sample_ok,calibrated=calibrated,required_pairs=n_required,
                  minimum_asset_pairs=threshold["min_pairs_per_asset"],
                  minimum_years=threshold["min_years"], minimum_quarters=threshold["min_quarters"],
                  minimum_match_rate=threshold["min_match_rate"],
                  required_power=threshold["required_power"],
                  mde_bp=max((r["mde_bp"] for r in stats),default=None),
                  worst_power=min((r["power"] for r in stats),default=None),
                  eff_pairs=min((r["effective_pairs"] for r in stats),default=None))
    for name, rows in (("annual",annual),("events",events),("power",stats),("prospective",sizes),("quarters",profile)):
        pd.DataFrame(rows).to_csv(output/f"{name}.csv",index=False,lineterminator="\n")
    return result


def run(output, registry):
    definitions = [freeze(p) for p in sorted(registry.glob("*.json"))]
    if not definitions or len({(r["id"],r["version"]) for r,_,_ in definitions})!=len(definitions):
        raise ValueError("registro vacío o versión duplicada")
    segments = pd.read_csv(INPUT/"segments.csv")
    sources = pd.read_csv(INPUT/"sources.csv")
    if sources.month.ge("2025-01-01").any():
        raise ValueError("manifiesto con archivos reservados")
    assets = {interval: sorted({sym for sym in sources[sources.interval==interval].symbol
              if (SOURCE_ROOT/sym.replace("/","")/interval).is_dir()}) for interval in ("15m","1d")}
    output.mkdir(parents=True,exist_ok=False)
    frozen = output/"registry"
    frozen.mkdir()
    registration = []
    for config,digest,raw in definitions:
        key = f"{config['id']}.v{config['version']}"
        name = key+".json"
        (frozen/name).write_bytes(raw)
        registration.append(dict(id=config["id"],version=config["version"],sha256=digest,file=name))
    _write_json(output/"registration.json",dict(version=__version__,hypotheses=registration,
                python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,
                inputs={p.as_posix():sha256(p.read_bytes()).hexdigest() for p in
                        (PROTOCOL,INPUT/"segments.csv", INPUT/"sources.csv")}))
    results = []
    for config,digest,_ in definitions:
        out = output/f"{config['id']}.v{config['version']}"
        out.mkdir()
        result = evaluate(config,digest,segments,assets,out)
        _write_json(out/"result.json",result)
        results.append(result)
    ordered = sorted((r for r in results if r["classification"]=="VIABLE"),
                     key=lambda r:(-r["worst_power"],-r["quarters"],r["required_assets"],r["id"]))
    _write_json(output/"result.json",dict(hypotheses=results,recommendation=ordered[0]["id"] if ordered else None))
    pd.DataFrame([{k:v for k,v in r.items() if not isinstance(v,(dict,list))}
                  | {f"{scenario}_{k}":v for scenario,cost in r["economic"].items() for k,v in cost.items()}
                  for r in results]).to_csv(output/"comparison.csv",index=False,lineterminator="\n")
    for r in results:
        print(r["id"],r["classification"],r["pairs"],r["worst_power"])


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("--registry",type=Path,default=REGISTRY)
    run(**vars(parser.parse_args()))
