"""Una cartera de perpetuos lineales. El riesgo se controla con la suma absoluta a marca."""
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal as D, ROUND_DOWN, localcontext
from itertools import groupby
from math import isfinite

import numpy as np
import pandas as pd

from quant_backtest.execution import ACCOUNTING_CONTEXT, BPS, ZERO, ExecutionCosts
from quant_backtest.metrics import equity_risk
from quant_backtest.perpetual import LinearPosition, funding_cash
from .contract import HOUR, RECIPE

CAPITAL = D(RECIPE["capital_usdt"])
COSTS = RECIPE["cost_per_side_bp"]
ESTIMATE = {k: 2*v for k, v in COSTS["base"].items()} | {"funding": RECIPE["funding_provision_bp"]}
ROUNDTRIP = sum(ESTIMATE.values())
FREEZE = D(RECIPE["freeze"])
ENTRY_CAP = D(RECIPE["entry_cap"])
QUANTUM = D(RECIPE["quantum"])
PARTICIPATION = D(RECIPE["participation"])


@dataclass
class Holding:
    position: LinearPosition
    exit: int
    record: dict
    payments: list = field(default_factory=list)


class Account:
    def __init__(self, panel, scenario, passive):
        self.panel = panel
        self.cost = COSTS["base" if scenario == "delay" else scenario]
        self.fees = ExecutionCosts(self.cost["fee"], self.cost["fee"], self.cost["spread"]+self.cost["slippage"])
        self.scenario = scenario
        self.share = D(RECIPE["passive" if passive else "per_asset"])
        self.cash = self.peak = CAPITAL
        self.max_exposure = self.drop = self.exposure = ZERO
        self.held = {}
        self.breaches, self.trades, self.decisions = [], [], []
        self.veto = Counter()
        self.fills = 0

    def observe(self, i, at, moment):
        value, gross = self.cash, ZERO
        for j, item in self.held.items():
            p = item.position
            bar = self.panel.marks[j][i]
            price = bar.close if moment == "cierre" else bar.open
            value += p.quantity*(price-p.entry)
            gross += abs(p.quantity)*price
        if value <= 0:
            raise ArithmeticError("Cuenta insolvente a marca. Se interrumpe el tramo.")
        self.peak = max(self.peak, value)
        self.drop = max(self.drop, 1-value/self.peak)
        self.max_exposure = max(self.max_exposure, gross/value)
        self.low = min(self.low, value)
        if not self.breaches and (gross > value or self.drop >= FREEZE):
            self.breaches.append(dict(at=at, event=moment, equity=str(value), nominal=str(gross),
                                      reason="exposición" if gross > value else "caída"))
        return value, gross

    def fund(self, i, simultaneous):
        if self.scenario == "free":
            return ZERO, ZERO
        due = []
        for j in self.held:
            payment = self.panel.funding[j].get(i)
            if payment and (payment.at == self.panel.marks[j][i].timestamp) == simultaneous:
                due.append((payment.at, self.panel.markets[j].symbol, j))
        initial = lowest = highest = self.cash
        for when, group in groupby(sorted(due), key=lambda row: row[0]):
            for _, _, j in group:
                payment = self.panel.funding[j][i]
                held = self.held[j]
                p = held.position
                if when <= p.last:
                    raise ValueError("Financiación duplicada o anterior a la posición.")
                mark = payment.mark if payment.mark is not None else self.panel.marks[j][i].open
                amount = funding_cash(p.quantity, payment.rate, mark)
                self.cash += amount
                p.funding += amount
                p.last = when
                held.payments.append(dict(at=when.isoformat(), rate=str(payment.rate), mark=str(mark),
                                          proxy=payment.mark is None, cash=str(amount)))
            self.observe(i, when.timestamp(), "pago" if simultaneous else "pago posterior")
            lowest, highest = min(lowest, self.cash), max(highest, self.cash)
        return lowest-initial, highest-initial

    def exit_order(self, j, i, unwind, last):
        if unwind or i == self.held[j].exit or last:
            return ("riesgo" if unwind else "vencimiento"), self.panel.markets[j].candles[i].open

    def close(self, j, at, reason, reference):
        item = self.held.pop(j)
        p = item.position
        result = p.settlement(reference)
        units = abs(p.quantity)
        spread = units*(p.reference+reference)*self.cost["spread"]/BPS
        exit_fee = result.fees-p.entry_fee
        self.cash += p.quantity*(result.exit-p.entry)-exit_fee
        self.fills += 1
        item.record.update(exit=at, exit_ref=str(reference), exit_fill=str(result.exit), exit_fee=str(exit_fee),
                           gross=str(result.gross), net=str(result.net), fees=str(result.fees), spread=str(spread),
                           slippage=str(result.slippage-spread), funding=str(result.funding),
                           payments=item.payments, reason=reason)

    def size(self, j, origin, value, target, unit, sign, ref):
        return target/unit, {}

    def allocation(self, value, gross, total, proposed):
        return min(D(1), max(ZERO, ENTRY_CAP*value-gross)/total)

    def batch(self, i, origin, at, predictions, threshold, due, value, gross):
        proposed = []
        total = ZERO
        for j, forecast in enumerate(predictions):
            index = len(self.decisions)
            self.decisions.append(None)
            quote = self.panel.markets[j].candles[origin].quote_asset_volume
            reason = None
            if forecast is None:
                reason = "efectivo"
            elif forecast == 0:
                reason = "empate"
            elif abs(forecast)-ROUNDTRIP <= threshold:
                reason = "margen"
            elif self.breaches:
                reason = "riesgo"
            elif j in self.held:
                reason = "ocupada"
            elif quote is None or quote < RECIPE["quote_min"]:
                reason = "liquidez"
            if reason:
                self.reject(index, reason)
                continue
            sign = 1 if forecast > 0 else -1
            ref = self.panel.markets[j].candles[i].open
            mark = self.panel.marks[j][i].open
            fill = ref*(1+sign*self.fees.slippage_bps/BPS)
            unit = max(ref, fill, mark)
            target = min(value*self.share, quote*PARTICIPATION)
            quantity, limits = self.size(j, origin, value, target, unit, sign, ref)
            if not quantity:
                self.reject(index, "volatilidad")
                continue
            total += quantity*(unit+fill*self.fees.entry_fee_bps/BPS+max(ZERO, sign*(fill-mark)))
            proposed.append((self.panel.markets[j].symbol, j, index, sign, quantity, ref, limits))
        if not proposed:
            return
        scale = self.allocation(value, gross, total, proposed)
        for symbol, j, index, sign, quantity, ref, limits in sorted(proposed):
            q = sign*(quantity*scale).quantize(QUANTUM, rounding=ROUND_DOWN)
            if not q:
                self.reject(index, "capacidad")
                continue
            if limits:
                limits.update(authorized=str(abs(q)), risk_usdt=str(abs(q)*limits.pop("unit_risk")))
            candle = self.panel.markets[j].candles[i]
            p = LinearPosition(candle.timestamp, value, q, ref, self.fees)
            self.cash -= p.entry_fee
            self.fills += 1
            signal = int(self.panel.markets[j].candles[origin].timestamp.timestamp())+3600
            record = dict(asset=symbol, signal=signal, entry=at, entry_ref=str(ref), entry_fill=str(p.entry),
                          entry_fee=str(p.entry_fee), qty=str(q), scale=str(scale), decision=index, **limits)
            self.decisions[index] = len(self.trades)
            self.trades.append(record)
            self.held[j] = Holding(p, due, record)

    def reject(self, index, reason):
        self.decisions[index] = reason
        self.veto[reason] += 1

    def intrabar(self, i, cash_before, debits, credits):
        # Los mínimos de distintas monedas solo acotan una posibilidad de pérdida simultánea.
        worst, best = [], []
        for j, item in self.held.items():
            p = item.position
            m = self.panel.marks[j][i]
            bounds = (p.quantity*(m.low-p.entry), p.quantity*(m.high-p.entry))
            worst.append(min(bounds))
            best.append(max(bounds))
        possible = cash_before+debits+sum(worst, ZERO)
        proved = self.low
        if worst:
            upper = cash_before+credits+sum(best, ZERO)
            proved = min(proved, upper+min(a-b for a,b in zip(worst, best, strict=True)))
        return min(possible, proved), proved


def simulate(panel, start, stop, predicted, threshold, scenario, *, passive=False):
    delay = 3 if scenario == "delay" else 2
    count = stop-start-6
    if (scenario not in (*COSTS, "delay") or not 0 <= start < stop-6 or stop > len(panel.markets[0].candles)
            or predicted is not None and (predicted.shape != (count, len(panel.markets))
                                          or not np.isfinite(predicted).all())
            or not isfinite(threshold) or threshold < 0):
        raise ValueError("Escenario o predicciones de futuros inválidos.")
    with localcontext(ACCOUNTING_CONTEXT):
        account = Account(panel, scenario, passive)
        return _run(account, start, stop, predicted, threshold, delay, passive)


def _run(book, start, stop, predicted, threshold, delay, passive, *, step=1, horizon=4, purge=6):
    first = book.panel.markets[0].candles
    stamp = int(first[start].timestamp.timestamp())
    equity, path, curve = [CAPITAL], [], [[stamp, float(CAPITAL), 0.]]
    for i in range(start, stop):
        at = stamp+(i-start)*3600
        unwind = bool(book.breaches)
        book.low, book.fills = equity[-1], 0
        book.observe(i, at, "apertura")
        if book.held:
            book.fund(i, True)
            for j in sorted(book.held, key=lambda k: book.panel.markets[k].symbol):
                order = book.exit_order(j, i, unwind, i == stop-1)
                if order:
                    book.close(j, at, *order)
        value, gross = book.observe(i, at, "tras salidas")
        origin = i-delay
        if (origin >= start and (origin+1)%step == 0 and origin+purge < stop and i+horizon < stop
                and (not passive or origin == start)):
            guesses = ([None]*len(book.panel.markets) if predicted is None else predicted[(origin-start)//step])
            book.batch(i, origin, at, guesses, threshold, stop-1 if passive else i+horizon, value, gross)
            book.observe(i, at, "tras entradas")
        cash_before = book.cash
        debits, credits = book.fund(i, False)
        value, gross = book.observe(i, at+3600, "cierre")
        book.exposure += gross/value
        possible, proved = book.intrabar(i, cash_before, debits, credits)
        if proved <= 0:
            raise ArithmeticError("Cuenta insolvente dentro de la hora. Se interrumpe el tramo.")
        path.append([at, str(equity[-1]), str(possible), str(proved), str(value), book.fills])
        equity.append(value)
        curve.append([at+3600, float(value), float(1-value/book.peak)])
    if book.held:
        raise ArithmeticError("Posición pendiente en la frontera temporal.")
    metrics = _metrics(book, equity)
    return dict(metrics=metrics, curve=curve, path=path, trades=book.trades, decisions=book.decisions,
                breaches=book.breaches, veto=dict(book.veto))


def _metrics(book, equity):
    trades = book.trades
    n = len(trades)
    gross, fees, spread, slip, funding = [sum((D(t[k]) for t in trades), ZERO)
                                         for k in ("gross", "fees", "spread", "slippage", "funding")]
    costs = fees+spread+slip
    net = equity[-1]-CAPITAL
    if abs(gross+funding-costs-net) > D(RECIPE["audit_tolerance_usdt"]):
        raise ArithmeticError("Los flujos de la cartera no concilian.")
    amounts = [D(t["net"]) for t in trades]
    gains, losses = [x for x in amounts if x > 0], [x for x in amounts if x < 0]
    turnover = sum((abs(D(t["qty"]))*(D(t["entry_fill"])+D(t["exit_fill"])) for t in trades), ZERO)
    basis = sum((abs(D(t["qty"]))*D(t["entry_ref"]) for t in trades), ZERO)
    paid = [p for t in trades for p in t["payments"]]
    proxies = [abs(D(p["cash"])) for p in paid if p["proxy"]]
    uncertainty = sum(proxies, ZERO)*RECIPE["proxy_stress_bp"]/BPS
    _, _, sharpe, _, _ = equity_risk(pd.Series(equity, dtype=object), HOUR)
    return dict(net=float(net/CAPITAL), gross=float(gross/CAPITAL), costs=float(costs/CAPITAL),
                net_usdt=str(net), gross_usdt=str(gross), fees=float(fees), spread=float(spread),
                slippage=float(slip), funding=float(funding), payments=len(paid), proxy_count=len(proxies),
                proxy_uncertainty=float(uncertainty), count=n, days=len({t["exit"]//86400 for t in trades}),
                win_rate=len(gains)/n if n else None, expectancy=float(net/n) if n else None,
                avg_win=float(sum(gains)/len(gains)) if gains else None,
                avg_loss=float(sum(losses)/len(losses)) if losses else None,
                concentration=float(max(gains)/sum(gains)) if gains else None,
                turnover=float(turnover/CAPITAL), exposure=float(book.exposure/(len(equity)-1)),
                max_exposure=float(book.max_exposure), drawdown=float(book.drop), risk=bool(book.breaches),
                sharpe=sharpe, break_even_bp=float(costs*BPS/basis) if basis else None,
                affordable_bp=float((gross+funding)*BPS/basis) if basis else None,
                affordable_usdt=float(gross+funding), cost_per_trade=float(costs/n) if n else None)
