"""Proyección de agregados archivados. Sin leer velas, eventos individuales ni etiquetas nuevas."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

# Archivo, familia (o campo que la identifica), cantidad, bruto, neto, unidad, otros campos.
ACCOUNT = ("total_trades", "gross_pnl", "net_pnl", "USDT")
CLASSIC = "symbol interval scenario start end phase parameters variant model fraction cohort"
LAB = "symbol scenario setup gross_r actual_cost_r expectancy_r"
BPS = ("gross", "base", "pb")
SOURCES = [
    ("v0.1.0-btc/metrics.json", "fixture-btc", *ACCOUNT, ""),
    ("v0.1.0-eth/metrics.json", "fixture-eth", *ACCOUNT, ""),
    ("historical-0.2.0/backtests.csv", "historical", *ACCOUNT, "symbol interval scenario strategy start_utc end_utc_exclusive"),
    ("lab-0.3.0/comparison.csv", "@strategy", *ACCOUNT, CLASSIC+" full_net_return cash_net_return matched_net_return"),
    ("study-0.4.0/experiments.jsonl", "@strategy", *ACCOUNT, CLASSIC+" strategy benchmark_return return_without_top3"),
    ("regimes-0.4.1/market/experiments.csv", "@strategy", *ACCOUNT, CLASSIC+" benchmark return_without_top3"),
    ("order-flow-0.5.0/events/comparison.csv", "pressure", "pairs", "gross_bp", "base_bp", "pb",
     "scope year symbol trend volatility stress_bp control_base_bp excess_bp"),
    ("research-feasibility-0.6.0/preflight/intraday-session-effects.v1.0.0/power.csv", "session",
     "pairs", "", "", "", "scenario quarters coverage fwer power mde_bp effective_pairs"),
    ("research-feasibility-0.6.0/preflight/volatility-compression-breakout.v1.0.0/power.csv", "compression",
     "pairs", "", "", "", "scenario quarters coverage fwer power mde_bp effective_pairs"),
    ("systematic-lab-0.7.0/BTC-summary.csv", "@setup", *ACCOUNT, LAB),
    ("systematic-lab-0.7.0/ETH-summary.csv", "@setup", *ACCOUNT, LAB),
    ("trade-economics-0.8.0/comparison.csv", "@setup", *ACCOUNT, LAB),
    ("entry-exit-0.9.0/comparison.csv", "D-exit", *ACCOUNT, LAB+" mode policy"),
    ("entry-exit-0.9.0/entry_summary.csv", "D-entry", "matched", "gross_bp", "net_bp", "pb",
     "symbol scenario status minutes period attempts control_net_bp delta_gross_bp delta_net_bp"),
    ("funding-0.10.0/summary.csv", "FRC-01", "valid", "gross", "net", "pb",
     "symbol tail hours group pairs paired_net control_net excess funding long_net short_net"),
    ("funding-0.10.0/primary.csv", "FRC-01", "valid", "gross", "net", "pb",
     "symbol tail hours group pairs paired_net control_net excess power mde80"),
    ("funding-0.11.0/economics.csv", "FRC-02", "n", "gross_bps", "net_bps", "pb",
     "symbol period orientation funding_bps commission_bps slippage_bps"),
    ("funding-0.11.0/predictive.csv", "FRC-02", "n", "", "", "", "symbol period hours variable slope oos_r2"),
    ("momentum-0.12.0/benchmarks.csv", "CSM-01", "days", "gross_bp", "net_bp", "pb/día", "strategy turnover net_low net_high"),
    ("momentum-0.12.0/periods.csv", "CSM-01", "days", "", "net", "pb/día", "axis period calendar ic spread"),
    ("carry-0.13.0/summary.csv", "CAR-01", "cycles", "", "net", "fracción", "symbol days mode spot_pnl perp_pnl funding fees slip cagr breaches"),
    ("carry-0.13.0/shocks.csv", "CAR-01", "", "", "", "", "symbol shock uncovered equity"),
    ("ofa-0.15.0/summary.csv", "OFA-01", "priced", "gross_bp", "net_bp", "pb", "symbol side signals pairs stress_bp"),
    ("flow-0.16.0/benchmark_summary.csv", "FPR-01", "", *BPS, "model exposure funding_pnl after stress"),
    ("flow-0.16.0/forecast_summary.csv", "FPR-01", "", "", "", "", "month model mse correlation"),
    ("flow-0.16.0/evaluation_summary.csv", "FPR-01", "n", *BPS, "axis group days correlation slope stress"),
    ("flow-0.16.0/diagnostic_summary.csv", "FPR-01", "n", "", "", "", "field corr_y corr_score"),
    ("leadlag-0.21.0/evaluation_summary.csv", "CML-01", "events", *BPS,
     "symbol period simultaneous lagged mse_zero mse_own mse_lag mse_vol mse_momentum mse_control mse_full gain stress control_base excess"),
    ("oi-0.22.0/counts.csv", "OI-01", "paired", "", "", "", "symbol month eligible drop contraction joint overlap unmatched"),
]


def records(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        if path.suffix == ".json":
            yield json.load(stream)
        elif path.suffix == ".jsonl":
            yield from map(json.loads, stream)
        else:
            yield from csv.DictReader(stream)


def extract(output):
    output.mkdir(parents=True, exist_ok=False)
    files = []
    with (output/"experiments.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow("source row hypothesis id origin count gross net unit detail".split())
        for i, (name, family, count, gross, net, unit, fields) in enumerate(SOURCES, 1):
            path = Path("results")/name
            for j, row in enumerate(records(path), 1):
                parent = row[family[1:]] if family.startswith("@") else family
                if row.get("variant") == "legacy":
                    parent = "historical"
                detail = {k: row[k] for k in fields.split() if row.get(k) not in (None, "")}
                writer.writerow([i, j, parent, row.get("id"), row.get("origin_id") or row.get("prior_id"),
                                 *(row[k] if k else "" for k in (count, gross, net)), unit,
                                 json.dumps(detail, separators=(",", ":"), ensure_ascii=False)])
            files.append([i, name, hashlib.sha256(path.read_bytes()).hexdigest(), j, count, gross, net])
    with (output/"sources.csv").open("w", encoding="utf8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow("source path sha256 rows count gross net".split())
        writer.writerows(files)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    extract(parser.parse_args().output)
