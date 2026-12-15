"""Auditoría de 0.7.0 y comparación de economía por operación."""
import argparse
import csv
from dataclasses import asdict, fields, replace
from datetime import datetime
from decimal import Decimal, localcontext
from hashlib import sha256
from itertools import groupby
from pathlib import Path
import platform
from statistics import mean

import numpy as np
import pandas as pd

from quant_backtest import __version__
from quant_backtest.context import frames
from quant_backtest.data import load_market
from quant_backtest.economics import Economics, excursions
from quant_backtest.engine import RESEARCH_END, run_backtest
from quant_backtest.execution import ACCOUNTING_CONTEXT, BPS, ZERO, ExecutionCosts
from quant_backtest.reporting import ORDER_FIELDS, _order_row, _trade_row, _write_json
from quant_backtest.setups import Setup

if __package__:
    from .study_070 import CAPITAL, INPUT, RATES, TRADE_FIELDS, duration, summarize, table
else:
    from study_070 import CAPITAL, INPUT, RATES, TRADE_FIELDS, duration, summarize, table

ARCHIVE = Path("results/systematic-lab-0.7.0")
PROTOCOL = Path("docs/protocolo-0.8.0.md")
TOL = Decimal("1e-20")


def require(check, message):
    if not check:
        raise ValueError(message)


def diagnose(market, result, trade):
    entry, exit_ = trade.entry, trade.exit
    buy, sell = entry.fill, exit_.fill
    e = entry.economics
    i = (entry.executed_at-market.candles[0].timestamp)//market.interval
    signal = market.candles[i-1].close
    o, stop, target = buy.reference_price, entry.protection.stop, entry.target
    budget = result.equity[i].equity*entry.protection.fraction
    cost = buy.fee+sell.fee+buy.slippage+sell.slippage
    require(i > 0 and o == market.candles[i].open and buy.quantity == sell.quantity
            and abs(trade.gross_pnl-cost-trade.net_pnl) <= TOL
            and abs(buy.quantity*(o-stop)+e.entry_cost+e.stop_exit_cost-entry.risk) <= TOL
            and entry.risk <= budget+TOL and buy.notional+buy.fee <= result.equity[i].cash,
            f"descuadre en compra {entry.id}")
    if exit_.reason == "stop":
        require(abs(trade.net_pnl+entry.risk) <= TOL, "pérdida distinta de 1R")
    tp = exit_.reason in ("target", "target_gap")
    if tp:
        require(abs(e.target_profit-trade.net_pnl) <= TOL
                and (target < e.break_even) == (trade.net_pnl < 0), "TP incoherente")
    return dict(buy_id=entry.id, signal_bar=entry.signal_bar, entry_at=entry.executed_at,
                exit_bar=exit_.executed_at, reason=exit_.reason, ambiguous=exit_.ambiguous,
                minutes_upper=duration(trade, market.interval), signal_close=signal, opening=o,
                entry_price=buy.price, exit_ref=sell.reference_price, exit_price=sell.price,
                signal_gap_bp=(o-signal)/signal*BPS, signal_fill_bp=(buy.price-signal)/signal*BPS,
                entry_slip_bp=(buy.price-o)/o*BPS,
                exit_slip_bp=(sell.reference_price-sell.price)/sell.reference_price*BPS,
                stop=stop, target=target, stop_bp=(o-stop)/o*BPS, target_bp=(target-o)/o*BPS,
                fill_stop_bp=(buy.price-stop)/buy.price*BPS, fill_target_bp=(target-buy.price)/buy.price*BPS,
                quantity=buy.quantity, budget=budget, **asdict(e), gross_pnl=trade.gross_pnl,
                net_pnl=trade.net_pnl, loss=max(ZERO,-trade.net_pnl), loss_r=max(ZERO,-trade.r_multiple),
                fees=buy.fee+sell.fee, slippage=buy.slippage+sell.slippage, actual_cost_r=cost/entry.risk,
                gross_r=trade.gross_pnl/entry.risk, net_r=trade.r_multiple, tp_loss=int(tp and trade.net_pnl<0),
                **asdict(excursions(market, trade)))


def describe(rows):
    data = pd.DataFrame(rows)
    data["cost"] = data.actual_cost_r.astype(float)
    outputs = []
    for field, edges in (("strategy", None), ("stop_bp", [0,10,25,50,100,200,np.inf]),
                         ("minutes_upper", [0,15,30,60,120,240,np.inf])):
        data["bucket"] = (data.setup if edges is None else
                          pd.cut(data[field].astype(float), edges, include_lowest=True).astype(str))
        for keys in ([], ["symbol", "setup"]):
            groups = data.groupby(["scenario", *keys, "bucket"])
            summary = groups.agg(n=("cost","size"), avg=("cost","mean"), tp_losses=("tp_loss","sum"))
            for q in (10, 25, 50, 75, 90, 95):
                summary[f"p{q}"] = groups.cost.quantile(q/100)
            outputs.append(summary.reset_index().assign(axis=field))
    return pd.concat(outputs, ignore_index=True).fillna({"symbol":"all","setup":"all"})


def periods(result):
    """Semestres UTC. Sin reiniciar la operación ni la cuenta."""
    out = []
    cursor = 0
    for (year, half), group in groupby(result.equity[:-1],
            key=lambda p: (p.timestamp.year, 1+(p.timestamp.month-1)//6)):
        n = sum(1 for _ in group)
        curve = result.equity[cursor:cursor+n+1]
        cursor += n
        first, end = curve[0].timestamp, curve[-1].timestamp
        trades = tuple(t for t in result.trades if first <= t.entry.executed_at < end)
        orders = tuple(o for o in result.orders if first <= o.signal_at < end)
        part = replace(result, trades=trades, orders=orders, equity=curve)
        stats = metrics(part)
        stats["realized_pnl"] = float(curve[-1].realized_pnl-curve[0].realized_pnl)
        out.append(dict(period=f"{year}-H{half}", start=first, end_exclusive=end, **stats))
    return out


def metrics(result):
    stats, _ = summarize(result)
    ts = result.trades
    gross = mean(t.gross_pnl/t.entry.risk for t in ts) if ts else None
    costs = mean((t.gross_pnl-t.net_pnl)/t.entry.risk for t in ts) if ts else None
    dates = {t.entry.executed_at.date() for t in ts}
    best = sorted((t.net_pnl for t in ts if t.net_pnl > 0), reverse=True)[:3]
    return dict(**stats, gross_r=gross, actual_cost_r=costs,
                net_ex_top3=sum((t.net_pnl for t in ts), ZERO)-sum(best),
                rejected_cost=sum(o.reason=="cost_limit" for o in result.orders),
                rejected_rr=sum(o.reason=="reward_limit" for o in result.orders),
                trading_days=len(dates), weeks=len({d.isocalendar()[:2] for d in dates}))


def check_row(row, keys, values):
    for k, v in zip(keys, values, strict=True):
        expected = v.isoformat() if isinstance(v, datetime) else "" if v is None else str(v)
        require(row[k] == expected, f"archivo 0.7.0 inconsistente en {k}")


def reconcile(result, archived, key):
    for trade, row in zip(result.trades, archived["trades"][key], strict=True):
        check_row(row, TRADE_FIELDS[:22], (*_trade_row(trade), trade.entry.signal_bar,
                  trade.entry.protection.stop, trade.entry.target, trade.entry.risk, trade.r_multiple,
                  trade.exit.reason, trade.exit.intrabar, trade.exit.ambiguous, duration(trade, result.interval)))
    for order, row in zip(result.orders, archived["orders"][key], strict=True):
        check_row(row, ORDER_FIELDS, _order_row(order))
    summary, = archived["summary"][key]
    require(abs(float(result.equity[-1].cash)-float(summary["cash_final"])) < 1e-8,
            "saldo final histórico distinto")


def archive(symbol):
    out = {}
    for name in ("trades","orders","summary"):
        with (ARCHIVE/f"{symbol}-{name}.csv").open(encoding="utf-8") as f:
            out[name] = {}
            for row in csv.DictReader(f):
                require(row["symbol"] == symbol, "activo distinto")
                out[name].setdefault((row["setup"],row["scenario"]), []).append(row)
            require(set(out[name]) == {(x,s) for x in "ABC" for s in RATES}, "cuentas incompletas")
    return out


def load(symbol):
    with (INPUT/"segments.csv").open(encoding="utf-8") as f:
        row, = [r for r in csv.DictReader(f) if r["file"] == f"{symbol}USDT_2023-03-25_2025-01-01.csv"]
    market = load_market(INPUT/row["file"], f"{symbol}/USDT", "15m")
    require(market.sha256 == row["sha256"] and len(market.candles) == 62208
            and market.candles[-1].timestamp+market.interval == RESEARCH_END
            and all(c.quote_asset_volume is not None for c in market.candles), "recorte incorrecto")
    return market


def analyze(market, setups, archived=None):
    points = list(frames(market))
    rows, summaries, halves, orders = [], [], [], []
    for name in setups:
        for scenario, rates in RATES.items():
            key = dict(symbol=market.symbol.split("/")[0], setup=name, scenario=scenario)
            strategy = Setup(name, ((c.timestamp,p) for c,p in zip(market.candles,points,strict=True)))
            result = run_backtest(market, strategy, initial_cash=CAPITAL, costs=ExecutionCosts(*rates))
            if archived is not None:
                reconcile(result, archived, (name,scenario))
            for order in result.orders:
                plan = order.protection
                i = (order.signal_bar-market.candles[0].timestamp)//market.interval
                point = points[i]
                quote = {f.name:getattr(order.economics,f.name,None) for f in fields(Economics)}
                orders.append({**key, **dict(zip(ORDER_FIELDS,_order_row(order),strict=True)),
                               "signal_close":market.candles[i].close, "vwap":point.daily.value,
                               "trend_4h":point.trend, "direction_1h":point.structure.direction,
                               "low_1h":point.structure.low,
                               "opening":market.candles[i+1].open if plan and order.attempted_at else None,
                               "stop":plan.stop if plan else None, "target":order.target,
                               "bars":plan.bars if plan else None, "intrabar":order.intrabar,
                               "ambiguous":order.ambiguous, **quote})
            rows.extend({**key, **diagnose(market,result,t)} for t in result.trades)
            summaries.append({**key, **metrics(result)})
            halves.extend({**key, **period} for period in periods(result))
            require(abs(sum(t.net_pnl for t in result.trades)+CAPITAL-result.equity[-1].cash) < TOL,
                    "descuadre del capital")
    return rows, summaries, halves, orders


def main(output, audit_only=False):
    output.mkdir(parents=True, exist_ok=False)
    files = [Path("research/study_080.py"), Path("research/study_070.py"), INPUT/"segments.csv",
             *sorted(Path("src/quant_backtest").glob("*.py")), *sorted(ARCHIVE.glob("*.csv"))]
    if not audit_only:
        files.append(PROTOCOL)
        (output/"protocol.md").write_bytes(PROTOCOL.read_bytes())
    sources = [load(s) for s in ("BTC","ETH")]
    _write_json(output/"registration.json", dict(version=__version__, python=platform.python_version(),
                pandas=pd.__version__, numpy=np.__version__, rates=RATES, audit_only=audit_only,
                sources={m.symbol:m.sha256 for m in sources},
                sha256={p.as_posix():sha256(p.read_bytes()).hexdigest() for p in files}))
    with localcontext(ACCOUNTING_CONTEXT):
        combined = [[],[],[],[]]
        for market in sources:
            old = archive(market.symbol.split("/")[0])
            for dest, batch in zip(combined, analyze(market,"ABC",old), strict=True):
                dest.extend(batch)
        require(len(combined[0]) == 13557, "recuento 0.7.0 incorrecto")
        describe(combined[0]).to_csv(output/"audit_distributions.csv", index=False, lineterminator="\n")
        print("0.7.0 conciliado",len(combined[0]),flush=True)
        if not audit_only:
            for market in sources:
                for dest, batch in zip(combined, analyze(market,("D","D0")), strict=True):
                    dest.extend(batch)
        for filename, rows in zip(("trades","comparison","periods","orders"), combined, strict=True):
            table(output/f"{filename}.csv", rows)
        if not audit_only:
            describe(combined[0][13557:]).to_csv(output/"new_distributions.csv", index=False, lineterminator="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--audit-only", action="store_true")
    args = parser.parse_args()
    main(args.output, args.audit_only)
