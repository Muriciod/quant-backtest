"""Aportes hipotéticos diarios de CSM-01 sobre un capital constante, sin órdenes."""
from dataclasses import dataclass
from decimal import Decimal, localcontext

from quant_backtest.execution import ACCOUNTING_CONTEXT, BPS, ZERO
from research.recover_0120 import HOUR
from research.um_0120 import DAY, END, START

CAPITAL = Decimal("10000")
BUDGET = CAPITAL / 2
SLIP = Decimal("0.0002")
FEE = Decimal("0.0005")
METHODS = ("momentum", "equal", "centered")


@dataclass(frozen=True, slots=True)
class Carry:
    known: Decimal
    proxy: Decimal
    charges: int
    estimated: int
    missing: int


EMPTY = Carry(ZERO, ZERO, 0, 0, 0)


@dataclass(frozen=True, slots=True)
class Contribution:
    quantity: Decimal
    change: Decimal
    close_change: Decimal
    turnover: Decimal
    gross: Decimal
    funding: Decimal
    proxy: Decimal
    slippage: Decimal
    fees: Decimal
    net: Decimal


def targets(rows, method):
    if method not in METHODS:
        raise ValueError(method)
    if not rows:
        return {}
    n = len(rows)
    if n < 20:
        raise ValueError("universo insuficiente")
    if method == "momentum":
        basis = {1: -1, 5: 1}
        weights = [Decimal(basis.get(x.pick.group, 0)) for x in rows]
    elif method == "equal":
        weights = [Decimal(1)]*n
    else:
        weights = [x.pick.midrank - Decimal(n+1)/2 for x in rows]
    scale = sum(map(abs, weights))
    if method != "equal" and sum(weights):
        raise ValueError("objetivos desequilibrados")
    return {x.pick.symbol: (BUDGET*w/scale if scale else ZERO) for x,w in zip(rows, weights, strict=True)}


def frictions(change):
    slip = abs(change) * SLIP
    return slip, abs(change+slip) * FEE


def carry(day, stop, entry, payments):
    """Flujo por unidad larga. Se asigna cada liquidación al tenedor previo al slot."""
    if not START <= day < stop <= day+DAY < END or day % DAY:
        raise ValueError("ventana de funding inválida")
    known = proxy = ZERO
    charges = estimated = missing = 0
    for slot in range(day+HOUR, stop+1, HOUR):
        if slot in payments:
            _, rate, mark = payments[slot]
            charges += 1
            if mark is None:
                proxy -= entry*rate
                estimated += 1
            else:
                known -= mark*rate
        elif slot % (8*HOUR) == 0:
            missing += 1
    return Carry(known, proxy, charges, estimated, missing)


def contribution(target, old_quantity, entry, exit_price, flows, close):
    quantity = target/entry
    change = target-old_quantity*entry
    end = -quantity*exit_price if close else ZERO
    slip, fee = frictions(change)
    last_slip, last_fee = frictions(end)
    gross = quantity*(exit_price-entry)
    funding, proxy = quantity*flows.known, quantity*flows.proxy
    slip += last_slip
    fee += last_fee
    return Contribution(quantity, change, end, abs(change)+abs(end), gross, funding, proxy, slip, fee,
                        gross+funding+proxy-slip-fee)


def passive(days, spot):
    """Compra al contado con comisiones incluidas en el presupuesto. Sin reinversión."""
    with localcontext(ACCOUNTING_CONTEXT):
        quantity = CAPITAL/(spot[days[0]]*(1+SLIP)*(1+FEE))
        results = []
        for day in days:
            start = quantity*spot[day]
            end = quantity*spot[day+DAY]
            change = start if day == days[0] else ZERO
            final = -end if day == days[-1] else ZERO
            slip, fees = frictions(change)
            s, f = frictions(final)
            record = dict(day=day, strategy="btc_spot", gross=end-start, turnover=change-final,
                          slippage=slip+s, fees=fees+f, funding=ZERO, proxy=ZERO, net=end-start-slip-s-fees-f)
            results.append(record)
            results.append({k: ZERO for k in record} | dict(day=day, strategy="cash"))
    return results


LEDGER = ("day", "strategy", "symbol", "entry", "exit", "previous_qty", "quantity", "target",
          "change", "close_change", "gross", "funding", "proxy", "slippage", "fees", "net",
          "charges", "estimated", "missing", "participation_bp", "status")


def rebalance(day, method, rows, flows, old, markets, final, emit):
    by_symbol = {r.pick.symbol: r for r in rows if r.entry is not None}
    desired = targets(rows, method)
    totals = dict.fromkeys(("turnover", "gross", "funding", "proxy", "slippage", "fees", "net"), ZERO)
    future = {}
    exposure = directional = upper = downside = largest = ZERO
    payments = proxies = missing = forced = alerts = 0
    for s in sorted(set(old) | set(by_symbol)):
        row = by_symbol.get(s)
        target = desired[s] if row else ZERO
        prior = old.get(s, ZERO)
        if not (target or prior):
            continue
        entry = markets[s][day].open
        end = row.exit if target else entry
        active = flows[s] if target else EMPTY
        terminal = bool(target and row.status == "terminal")
        item = contribution(target, prior, entry, end, active, terminal or final)
        if target and not (terminal or final):
            future[s] = item.quantity
        for key in totals:
            totals[key] += getattr(item, key)
        previous_volume = markets[s][day-DAY].quote_asset_volume
        end_volume = previous_volume if terminal else markets[s][day].quote_asset_volume
        peak = max(abs(item.change)/previous_volume, abs(item.close_change)/end_volume)*BPS
        largest = max(largest, peak)
        alerts += peak > 10
        payments += active.charges
        proxies += active.estimated
        missing += active.missing
        forced += terminal
        exposure += abs(target)
        directional += target
        bar = markets[s][day]
        upper += abs(item.quantity)*bar.high
        downside += item.quantity*((bar.low if target > 0 else bar.high)-entry)
        emit((day, method, s, entry, end, prior, item.quantity, target, item.change, item.close_change,
              item.gross, item.funding, item.proxy, item.slippage, item.fees, item.net, active.charges,
              active.estimated, active.missing, peak, row.status if target else "removed"))
    if exposure+totals["slippage"]+totals["fees"] > CAPITAL:
        raise ValueError("nominal o fricción por encima del capital")
    return future, dict(day=day, strategy=method, **totals, exposure=exposure, directional=directional,
                        high_bound=upper, adverse_gross=downside, payments=payments, estimates=proxies,
                        missing=missing, forced=forced, participation_bp=largest, alerts=alerts)


def compare(dates, observed, markets, payments, settlements, spot, emit):
    if not dates or dates != list(range(dates[0], dates[-1]+DAY, DAY)) or dates[-1]+DAY >= END:
        raise ValueError("se requiere una comparación diaria contigua anterior a 2025")
    state = {method: {} for method in METHODS}
    output = []
    with localcontext(ACCOUNTING_CONTEXT):
        for day in dates:
            rows = observed.get(day, [])
            flows = {}
            for r in rows:
                if r.entry is None:
                    continue
                s = r.pick.symbol
                stop = day+DAY
                if r.status == "terminal":
                    cutoff = settlements.get(s)
                    stop = cutoff if cutoff and day < cutoff <= stop else stop-1
                flows[s] = carry(day, stop, r.entry, payments[s])
            for method in METHODS:
                state[method], result = rebalance(day, method, rows, flows, state[method], markets,
                                                  day == dates[-1], emit)
                output.append(result)
    if any(state.values()):
        raise ValueError("posiciones hipotéticas pendientes al corte")
    return output + passive(dates, spot)
