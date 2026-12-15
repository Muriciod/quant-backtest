"""Audita entradas de D y compara salidas protegidas con dos modos de ejecución."""
import argparse
import csv
from collections import defaultdict
from dataclasses import asdict, replace
from decimal import Decimal, localcontext
from hashlib import sha256
from pathlib import Path

import numpy as np
import pandas as pd

from quant_backtest import __version__
from quant_backtest.context import frames, Levels
from quant_backtest.engine import BacktestResult, run_backtest
from quant_backtest.execution import ACCOUNTING_CONTEXT, ZERO, ExecutionCosts
from quant_backtest.exit_management import ExitUpdate, protect_profit
from quant_backtest.reporting import ORDER_FIELDS, _order_row, _write_csv, _write_json
from quant_backtest.setups import Setup, decision
from quant_backtest.strategies import Signal

if __package__:
    from .study_080 import load, diagnose, periods, metrics, require, table, check_row, RATES, CAPITAL
else:
    from study_080 import load, diagnose, periods, metrics, require, table, check_row, RATES, CAPITAL

ARCHIVE = Path("results/trade-economics-0.8.0")
PROTOCOL = Path("docs/protocolo-0.9.0.md")
HORIZONS = (2, 4, 8, 16, 32)


def choose_control(index, candidates, vol, used):
    if not np.isfinite(vol[index]) or vol[index] <= 0:
        return None
    eligible = (j for j in candidates if index-90*96 <= j < index-32
                and j not in used and .8 <= vol[j]/vol[index] <= 1.25)
    return min(eligible, key=lambda j:(abs(np.log(vol[j]/vol[index])), -j), default=None)


def paths(prices, index, costs):
    if index + HORIZONS[-1] > len(prices):
        return
    opening = prices[index,0]
    enter = (1+float(costs.slippage_bps)/10000)*(1+float(costs.entry_fee_bps)/10000)
    leave = (1-float(costs.slippage_bps)/10000)*(1-float(costs.exit_fee_bps)/10000)
    for n in HORIZONS:
        data = prices[index:index+n]
        ratio = data[-1,3]/opening
        yield dict(minutes=n*15, gross_bp=(ratio-1)*10000, net_bp=(ratio*leave/enter-1)*10000,
                   mfe_bp=(data[:,1].max()/opening-1)*10000,
                   mae_bp=(1-data[:,2].min()/opening)*10000)


def audit_entries(market, points, original, costs):
    bars = market.candles
    prices = np.array([(c.open,c.high,c.low,c.close) for c in bars], dtype=float)
    trailing = pd.Series(np.log(prices[:,3])).diff().rolling(16).std(ddof=0).shift().to_numpy()
    states, controls = {}, defaultdict(list)
    for i,(bar,point) in enumerate(zip(bars[:-1],points[:-1],strict=True),1):
        key = i%96, point.trend, point.structure.direction
        states[i] = key
        if decision("D",bar,point,Levels()) is Signal.HOLD:
            controls[key].append(i)
    by_state = defaultdict(set)
    rows = []
    for order in original.orders:
        if order.side != "buy":
            continue
        require(order.attempted_at is not None, "entrada D sin intento")
        i = (order.attempted_at-bars[0].timestamp)//market.interval
        used = by_state[order.status]
        outcomes = list(paths(prices,i,costs))
        j = choose_control(i,controls[states[i]],trailing,used) if outcomes else None
        if j is not None:
            used.add(j)
        comparison = {x["minutes"]:x for x in paths(prices,j,costs)} if j is not None else {}
        minutes = {x["minutes"]: x for x in outcomes}
        for n in HORIZONS:
            k = n*15
            o, c = minutes.get(k,{}), comparison.get(k,{})
            rows.append(dict(entry_at=order.attempted_at, status=order.status, reason=order.reason,
                             control_at=bars[j].timestamp if j is not None else None,
                             match="matched" if c else "no_control" if o else "cutoff",
                             trend=states[i][1], structure=states[i][2], vol=trailing[i],
                             control_vol=trailing[j] if j is not None else None, minutes=k,
                             **{key:o.get(key) for key in ("gross_bp","net_bp","mfe_bp","mae_bp")},
                             **{"control_"+key:c.get(key) for key in ("gross_bp","net_bp","mfe_bp","mae_bp")},
                             delta_gross_bp=o["gross_bp"]-c["gross_bp"] if c else None,
                             delta_net_bp=o["net_bp"]-c["net_bp"] if c else None))
    return rows


def replay(market, original, costs, manager):
    """Ejecuta cada entrada original con el efectivo de referencia y acumula sus cambios de equity."""
    first = market.candles[0].timestamp
    orders, trades, updates = [], [], []
    marks = [ZERO]*len(original.equity)
    realized = [ZERO]*len(marks)
    positions = {}
    for ref in original.trades:
        i = (ref.entry.executed_at-first)//market.interval
        j = (ref.exit.executed_at-first)//market.interval
        signal_at, plan = ref.entry.signal_bar, ref.entry.protection

        class ArchivedEntry:
            def on_close(self, candle, account):
                return plan if candle.timestamp == signal_at else Signal.HOLD

        cash = original.equity[i].cash
        window = replace(market,candles=market.candles[i-1:j+1])
        isolated = run_backtest(window,ArchivedEntry(),initial_cash=cash,costs=costs,manage_exit=manager)
        trade, = isolated.trades
        require(trade.entry.fill == ref.entry.fill and trade.entry.risk == ref.entry.risk
                and trade.entry.target == ref.entry.target,"entrada fija divergente")
        entry = replace(trade.entry,id=ref.entry.id)
        exit_ = replace(trade.exit,id=ref.exit.id)
        orders.extend((entry,exit_))
        trades.append(replace(trade,entry=entry,exit=exit_))
        updates.extend(replace(u,entry_id=entry.id) for u in isolated.stop_updates)
        for k,(prev,p) in enumerate(zip(isolated.equity,isolated.equity[1:]),i):
            marks[k] += p.equity-prev.equity
            realized[k] += p.realized_pnl-prev.realized_pnl
            if p.quantity:
                require(k not in positions,"posiciones fijas superpuestas")
                positions[k] = p
    curve = []
    equity = original.equity[0].equity
    pnl = ZERO
    for k,p in enumerate(original.equity):
        pnl += realized[k]
        equity += marks[k]
        position = positions.get(k)
        value = position.equity-position.cash if position else ZERO
        curve.append(replace(p,cash=equity-value,quantity=position.quantity if position else ZERO,
                             equity=equity,realized_pnl=pnl,unrealized_pnl=position.unrealized_pnl if position else ZERO))
    return BacktestResult(market.symbol,market.interval,tuple(curve),tuple(orders),tuple(trades),
                          stop_updates=tuple(updates))


def archived_d():
    result = defaultdict(list)
    for name in ("orders","trades","comparison"):
        with (ARCHIVE/f"{name}.csv").open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row["setup"] == "D":
                    result[name,row["symbol"],row["scenario"]].append(row)
    return result


def check_reference(market, original, archive, key):
    for order, row in zip(original.orders,archive["orders",*key],strict=True):
        check_row(row,ORDER_FIELDS,_order_row(order))
    for trade, row in zip(original.trades,archive["trades",*key],strict=True):
        observed = diagnose(market,original,trade)
        check_row(row,tuple(observed),observed.values())
    summary, = archive["comparison",*key]
    require(abs(float(summary["cash_final"])-float(original.equity[-1].cash))<1e-7,"saldo de referencia distinto")


def choose_exit(policy, point_at):
    if policy == "profit":
        return protect_profit
    if policy == "structure":
        def structure(bar, entry, costs):
            return ExitUpdate(close=True) if point_at[bar.timestamp].structure.direction == -1 else None
        return structure
    return None


def full_run(market, points, costs, manager=None):
    setup = Setup("D",zip((bar.timestamp for bar in market.candles),points,strict=True))
    return run_backtest(market,setup,initial_cash=CAPITAL,costs=costs,manage_exit=manager)


def common_window(market, prices, trade, costs):
    i = (trade.entry.executed_at-market.candles[0].timestamp)//market.interval
    rows = list(paths(prices,i,costs))
    return dict(mfe_8h_bp=rows[-1]["mfe_bp"] if rows else None,
                mae_8h_bp=rows[-1]["mae_bp"] if rows else None)


def compact_metrics(result, group):
    data = metrics(result)
    for reason in ("structure_exit","profit_stop","profit_gap"):
        data[reason] = sum(t.exit.reason == reason for t in result.trades)
    count = data["structure_exit"]+data["profit_stop"]+data["profit_gap"]
    data["policy_exit_rate"] = count/len(group) if group else None
    return {**data, **window_summary(group)}


def window_summary(group):
    ok = [r for r in group if r["mfe_8h_bp"] is not None]
    return dict(complete_8h=len(ok),
                mean_mfe_8h_bp=np.mean([r["mfe_8h_bp"] for r in ok]) if ok else None,
                mean_mae_8h_bp=np.mean([r["mae_8h_bp"] for r in ok]) if ok else None)


def entry_summary(rows):
    data = pd.DataFrame(rows)
    data["period"] = pd.to_datetime(data.entry_at).map(lambda d:f"{d.year}-H{1+(d.month-1)//6}")
    fields = ["symbol","scenario","status","minutes"]
    output = []
    for frame in (data,data.assign(period="all")):
        for key,g in frame.groupby([*fields,"period"]):
            matched = g[g.match=="matched"]
            n = len(g)
            row = dict(zip([*fields,"period"],key,strict=True),attempts=n,matched=len(matched),
                       cutoff=sum(g.match=="cutoff"),coverage=len(matched)/n)
            for name in ("gross_bp","net_bp","mfe_bp","mae_bp","control_gross_bp","control_net_bp",
                         "delta_gross_bp","delta_net_bp"):
                row[name] = matched[name].mean()
            row["all_gross_bp"] = g.gross_bp.mean()
            output.append(row)
    return output


def gate(rows, summary):
    all_base = {(r["symbol"],r["minutes"]): r for r in summary if
                r["scenario"]=="base" and r["status"]=="filled" and r["period"]=="all"}
    symbols = ("BTC","ETH")
    primary = all(all_base[s,120]["coverage"]>=.7 and all_base[s,120]["delta_gross_bp"]>0 for s in symbols)
    neighbors = any(all(all_base[s,n]["delta_gross_bp"]>0 for s in symbols) for n in (60,240))
    pooled = defaultdict(list)
    for r in rows:
        if r["scenario"]=="base" and r["status"]=="filled" and r["minutes"]==120 and r["match"]=="matched":
            d = r["entry_at"]
            pooled[f"{d.year}-H{1+(d.month-1)//6}"].append(r["delta_gross_bp"])
    halves = {k:float(np.mean(v)) for k,v in sorted(pooled.items())}
    stable = sum(x>0 for x in halves.values())>=3
    return dict(promising=bool(primary and neighbors and stable), primary=bool(primary),
                neighbors=bool(neighbors), stable=bool(stable), pooled_semesters_bp=halves)


def study(output):
    output.mkdir(parents=True,exist_ok=False)
    archive = archived_d()
    files = [PROTOCOL,*sorted(Path("research").glob("study_0[789]0.py")),
             *sorted((Path("src")/"quant_backtest").glob("*.py")),
             *(ARCHIVE/f"{n}.csv" for n in ("orders","trades","comparison"))]
    markets = {symbol:load(symbol) for symbol in ("BTC","ETH")}
    (output/"protocol.md").write_bytes(PROTOCOL.read_bytes())
    _write_json(output/"registration.json",dict(version=__version__, rates=RATES,numpy=np.__version__,
                 pandas=pd.__version__,sources={s:m.sha256 for s,m in markets.items()},
                 sha256={p.as_posix():sha256(p.read_bytes()).hexdigest() for p in files}))
    entries, all_trades, reports, halves, changes, paired, orders = [],[],[],[],[],[],[]
    with localcontext(ACCOUNTING_CONTEXT):
        references = {}
        for symbol,market in markets.items():
            points = list(frames(market))
            for scenario,rates in RATES.items():
                costs = ExecutionCosts(*rates)
                original = full_run(market,points,costs)
                check_reference(market,original,archive,(symbol,scenario))
                entries.extend(dict(symbol=symbol,scenario=scenario,**x) for x in audit_entries(market,points,original,costs))
                references[symbol,scenario] = points,original
        summary = entry_summary(entries)
        verdict = gate(entries,summary)
        table(output/"entries.csv",entries)
        table(output/"entry_summary.csv",summary)
        _write_json(output/"entry_decision.json",verdict)
        print("Entradas auditadas",len(entries)//len(HORIZONS),flush=True)
        for (symbol,scenario),(points,original) in references.items():
            market = markets[symbol]
            costs = ExecutionCosts(*RATES[scenario])
            prices = np.array([(c.open,c.high,c.low,c.close) for c in market.candles],dtype=float)
            point_at = {c.timestamp:p for c,p in zip(market.candles,points,strict=True)}
            for policy in ("original","structure","profit"):
                manager = choose_exit(policy,point_at)
                fixed = replay(market,original,costs,manager)
                full = full_run(market,points,costs,manager) if manager else original
                if manager is None:
                    require(all(abs(a.equity-b.equity)<Decimal("1e-20")
                                for a,b in zip(full.equity,fixed.equity,strict=True)),
                            "curva de referencia divergente")
                for a,b in zip(original.trades,fixed.trades,strict=True):
                    require(b.exit.executed_at<=a.exit.executed_at,"salida alternativa más tardía")
                    paired.append(dict(symbol=symbol,scenario=scenario,policy=policy,
                        entry_at=a.entry.executed_at, original_exit=a.exit.executed_at,
                        alternate_exit=b.exit.executed_at, original_reason=a.exit.reason, alternate_reason=b.exit.reason,
                        original_r=a.r_multiple, alternate_r=b.r_multiple, delta_r=b.r_multiple-a.r_multiple))
                for mode,result in (("fixed",fixed),("full",full)):
                    key = dict(symbol=symbol,scenario=scenario,mode=mode,policy=policy)
                    group = []
                    for t in result.trades:
                        # El presupuesto fijo proviene de la cuenta original.
                        diagnostic = diagnose(market,full if mode=="full" else original,t)
                        group.append({**key,**diagnostic,**common_window(market,prices,t,costs)})
                    all_trades.extend(group)
                    changes.extend({**key,**asdict(u)} for u in result.stop_updates)
                    orders.extend((*key.values(),*_order_row(o)) for o in result.orders)
                    reports.append({**key,**compact_metrics(result,group)})
                    for p in periods(result):
                        subset = [x for x in group if p["start"]<=x["entry_at"]<p["end_exclusive"]]
                        policy_exits = sum(x["reason"] in ("structure_exit","profit_stop","profit_gap") for x in subset)
                        halves.append({**key,**p,**window_summary(subset), "policy_exits":policy_exits,
                                       "policy_exit_rate":policy_exits/len(subset) if subset else None})
                require(abs(sum(t.net_pnl for t in full.trades)+CAPITAL-full.equity[-1].cash)<Decimal("1e-20")
                        and abs(sum(t.net_pnl for t in fixed.trades)+CAPITAL-fixed.equity[-1].cash)<Decimal("1e-20"),
                        "saldo no conciliado")
            print(symbol,scenario,"conciliado",flush=True)
    for filename, rows in (("trades",all_trades),("comparison",reports),("periods",halves),("paired",paired)):
        table(output/f"{filename}.csv",rows)
    _write_csv(output/"orders.csv",("symbol","scenario","mode","policy",*ORDER_FIELDS),orders)
    _write_csv(output/"stop_updates.csv",("symbol","scenario","mode","policy","entry_id","effective_at","stop"),
               (tuple(r.values()) for r in changes))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    study(parser.parse_args().output)
