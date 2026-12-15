"""Reproduce las 18 cuentas del registro 0.7.0 sin acceso de red."""
import argparse
import csv
from decimal import Decimal, localcontext
from hashlib import sha256
from pathlib import Path
import platform
from statistics import mean

import numpy as np
import pandas as pd

from quant_backtest import __version__
from quant_backtest.context import frames
from quant_backtest.data import load_market
from quant_backtest.engine import RESEARCH_END, run_backtest
from quant_backtest.execution import ACCOUNTING_CONTEXT, ExecutionCosts
from quant_backtest.metrics import calculate_metrics
from quant_backtest.regimes import DAY, daily_labels
from quant_backtest.reporting import ORDER_FIELDS, _order_row, _trade_row, _write_csv, _write_json
from quant_backtest.setups import Setup
from quant_backtest.trade_chart import chart

INPUT = Path("results/order-flow-0.5.0/inputs")
PROTOCOL = Path("docs/protocolo-0.7.0.md")
RATES = {"base": (10, 12, 5), "reduced": (2, 2, 1), "stress": (25, 25, 20)}
CAPITAL = Decimal(10000)
TRADE_FIELDS = ("buy_id", "sell_id", "entry_at", "exit_bar", "quantity", "entry_price", "exit_price",
                "entry_fee", "exit_fee", "entry_slippage", "exit_slippage", "gross_pnl", "net_pnl",
                "signal_bar", "stop", "target", "risk", "net_r", "reason", "intrabar", "ambiguous",
                "minutes_upper", "regime", "daily_vwap", "trend_4h", "prior_low_1h", "event_1h")


def duration(t, step):
    return (t.exit.executed_at - t.entry.executed_at + step*t.exit.intrabar).total_seconds()/60


def summarize(result):
    stats, drawdown = calculate_metrics(result)
    ts = result.trades
    curve = result.equity
    stride = DAY // result.interval
    days = []
    for i in range(0, len(curve)-1, stride):
        points = curve[i:i+stride+1]
        if points[0].quantity or points[-1].quantity or len(points) != stride+1:
            raise ValueError("día incompleto o posición nocturna")
        loss = 1 - min(p.equity for p in points)/points[0].equity
        dd = drawdown.iloc[i:i+stride+1].max()
        days.append(dict(date=points[0].timestamp.date(), start=points[0].equity,
                         end=points[-1].equity, loss=loss, drawdown=dd,
                         daily_breach=int(loss >= Decimal(".01")), dd_breach=int(dd >= .05)))
    wins = [t.r_multiple for t in ts if t.net_pnl > 0]
    losses = [-t.r_multiple for t in ts if t.net_pnl < 0]
    gains = sorted((t.net_pnl for t in ts if t.net_pnl > 0), reverse=True)
    risks = [t.entry.risk / curve[(t.entry.executed_at-curve[0].timestamp)//result.interval].equity
             for t in ts]
    stats.update(expectancy_r=float(mean(t.r_multiple for t in ts)) if ts else None,
                 realized_rr=float(mean(wins)/mean(losses)) if wins and losses else None,
                 top3_share=float(sum(gains[:3])/sum(gains)) if gains else None,
                 max_daily_loss=float(max(day["loss"] for day in days)),
                 daily_breach_days=sum(day["daily_breach"] for day in days),
                 dd_breach_days=sum(day["dd_breach"] for day in days),
                 max_risk=float(max(risks, default=0)), days=len(days), trades_day=len(ts)/len(days),
                 mean_minutes_upper=mean(duration(t, result.interval) for t in ts) if ts else None,
                 ambiguous=sum(t.exit.ambiguous for t in ts),
                 rejected=sum(o.status == "rejected" for o in result.orders))
    return stats, days


def table(path, rows):
    _write_csv(path, tuple(rows[0]), (tuple(r.values()) for r in rows))


def evaluate(market, output):
    labels = daily_labels(market)
    points = list(frames(market))
    bars = market.candles
    start = bars[0].timestamp
    symbol = market.symbol.split("/")[0]
    summaries, regimes, daily, orders, trades = [], [], [], [], []
    for setup in "ABC":
        for scenario, rates in RATES.items():
            key = dict(symbol=symbol, setup=setup, scenario=scenario)
            strategy = Setup(setup, ((bar.timestamp, p) for bar, p in zip(bars, points, strict=True)))
            result = run_backtest(market, strategy, initial_cash=CAPITAL, costs=ExecutionCosts(*rates))
            stats, days = summarize(result)
            summaries.append({**key, **stats})
            daily.extend({**key, **day} for day in days)
            for order in result.orders:
                plan = order.protection
                orders.append((*key.values(), *_order_row(order), plan.stop if plan else None,
                               plan.bars if plan else None, order.target, order.risk,
                               order.intrabar, order.ambiguous))
            seen = set()
            groups = {label[0]: [] for label in labels}
            for t in result.trades:
                i = (t.entry.signal_bar - start)//market.interval
                regime = labels[(t.entry.executed_at - start)//DAY][0]
                groups[regime].append(t)
                trades.append((*key.values(), *_trade_row(t), t.entry.signal_bar, t.entry.protection.stop,
                               t.entry.target, t.entry.risk, t.r_multiple, t.exit.reason, t.exit.intrabar,
                               t.exit.ambiguous, duration(t, market.interval), regime, points[i].daily.value,
                               points[i].trend, points[i-1].structure.low if i else None, points[i].structure.event))
                if scenario == "base" and (t.net_pnl or t.exit.ambiguous):
                    kind = "ambigua" if t.exit.ambiguous else "ganadora" if t.net_pnl > 0 else "perdedora"
                    if kind not in seen:
                        chart(output/f"{symbol}-{setup}-{kind}.svg", f"{market.symbol} · {setup}",
                              market, points, t)
                        seen.add(kind)
            for regime, group in groups.items():
                regimes.append(dict(**key, regime=regime, days=sum(l[0] == regime for l in labels),
                                    trades=len(group), net_pnl=sum(t.net_pnl for t in group),
                                    expectancy_r=mean(t.r_multiple for t in group) if group else None))
    table(output/f"{symbol}-summary.csv", summaries)
    table(output/f"{symbol}-daily.csv", daily)
    table(output/f"{symbol}-regimes.csv", regimes)
    prefix = ("symbol", "setup", "scenario")
    _write_csv(output/f"{symbol}-orders.csv", (*prefix, *ORDER_FIELDS, "stop", "bars", "target", "risk",
                                              "intrabar", "ambiguous"), orders)
    _write_csv(output/f"{symbol}-trades.csv", (*prefix, *TRADE_FIELDS), trades)


def main(output):
    output.mkdir(parents=True, exist_ok=False)
    with (INPUT/"segments.csv").open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    sources = []
    for symbol in ("BTC/USDT", "ETH/USDT"):
        filename = symbol.replace("/", "")+"_2023-03-25_2025-01-01.csv"
        row, = [r for r in rows if r["symbol"] == symbol and r["file"] == filename]
        sources.append(row)
    files = [PROTOCOL, Path("research/study_070.py"), *sorted(Path("src/quant_backtest").glob("*.py"))]
    (output/"protocol.md").write_bytes(PROTOCOL.read_bytes())
    _write_json(output/"registration.json", dict(version=__version__, python=platform.python_version(),
                numpy=np.__version__, pandas=pd.__version__, rates=RATES, sources=sources,
                sha256={p.as_posix():sha256(p.read_bytes()).hexdigest() for p in files}))
    with localcontext(ACCOUNTING_CONTEXT):
        for row in sources:
            market = load_market(INPUT/row["file"], row["symbol"], "15m")
            if (market.sha256 != row["sha256"] or len(market.candles) != int(row["bars"])
                    or market.candles[0].timestamp.date().isoformat() != "2023-03-25"
                    or market.candles[-1].timestamp+market.interval != RESEARCH_END
                    or any(c.quote_asset_volume is None for c in market.candles)):
                raise ValueError("recorte fuera del protocolo")
            evaluate(market, output)
            print(row["symbol"], "completo", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    main(parser.parse_args().output)
