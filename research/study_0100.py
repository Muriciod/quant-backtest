"""FRC-01. Ejecutar desde la raíz con python -m research.study_0100 RUTA_NUEVA."""
import argparse
from collections import defaultdict
from copy import copy
from dataclasses import asdict
from decimal import Decimal, ROUND_DOWN, localcontext
from hashlib import sha256
from pathlib import Path
from platform import python_version
from statistics import NormalDist

import numpy as np
import pandas as pd

from quant_backtest import __version__
from quant_backtest.execution import ACCOUNTING_CONTEXT, BPS, ExecutionCosts
from quant_backtest.perpetual import LinearPosition
from quant_backtest.reporting import _write_csv, _write_json
from . import um
from .um import H

PROTOCOL = Path("docs/protocolo-0.10.0.md")
PROTOCOL_HASH = "a93ece4a991853b5b1dc255eeca0f1e0edfc27e616d92bdc30fb36d61d242a59"
HORIZONS = (4, 8, 24)
COSTS = ExecutionCosts(5, 5, 2)
CAPITAL = Decimal(10000)


def tail(rate):
    return "positive" if rate >= Decimal(".0003") else "negative" if rate <= Decimal("-.0001") else ""


def state(slot, closes):
    midnight = slot.replace(hour=0)
    if midnight-169*H not in closes:
        return "", None
    prices = [float(closes[midnight-i*H]) for i in range(169, 0, -1)]
    return ("up" if prices[-1] >= prices[0] else "down"), float(np.std(np.diff(np.log(prices))))


def control(slot, vol, candidates, used):
    allowed = (t for t, v in candidates.items()
               if t.strftime("%Y%m%H") == slot.strftime("%Y%m%H") and t < slot-24*H
               and 2/3 <= v/vol <= 1.5 and all(abs(t-other) > 24*H for other in used))
    return min(allowed, key=lambda t: (abs(np.log(candidates[t]/vol)), -t.timestamp()), default=None)


def calendar(closes, paid):
    # Ninguna marca de pago posterior participa en la selección o el emparejamiento.
    records, used = [], []
    states, candidates = {}, defaultdict(dict)
    last = None
    for slot, (instant, rate, _) in paid.items():
        if not slot <= instant < slot+H/2:
            raise ValueError("tasa aún no observable")
        if slot.date() not in states:
            states[slot.date()] = state(slot, closes)
        regime, vol = states[slot.date()]
        sign, match = tail(rate), None
        if not vol:
            status = "warmup"
        elif (slot+25*H).month != slot.month:
            status = "boundary"
        elif not sign:
            status = "ordinary"
            if 0 <= rate <= Decimal(".0001"):
                candidates[regime][slot] = vol
        elif last and slot-last <= 24*H:
            status = "overlap"
        else:
            last = slot
            match = control(slot, vol, candidates[regime], used)
            status = "matched" if match else "unmatched"
            if match:
                used.append(match)
        records.append(dict(slot=slot, paid_at=instant, signal=slot+H/2, rate=rate, tail=sign,
                            regime=regime, volatility=vol, status=status, control=match))
    return records


def simulate(slot, side, bars, marks, paid):
    start = slot+H
    crossings = {slot+i*H: paid[slot+i*H] for i in (8, 16, 24)}
    if any(mark is None for _, _, mark in crossings.values()):
        return None
    with localcontext(ACCOUNTING_CONTEXT):
        ref = bars[start].open
        qty = side*(Decimal(2500)/ref).quantize(Decimal(".00000001"), rounding=ROUND_DOWN)
        p = LinearPosition(start, CAPITAL, qty, ref, COSTS)
        outcomes, flows, valuations = [], [], []
        for hours in range(1, 25):
            stamp = start + (hours-1)*H
            mark = marks[stamp]
            p.check_exposure(mark.low)
            p.check_exposure(mark.high)
            if stamp in crossings:
                at, rate, price = crossings[stamp]
                if not stamp <= at < stamp+H:
                    raise ValueError("pago fuera de vela")
                p.check_exposure(price)
                cash = p.fund(at, rate, price)
                for value in (mark.low, mark.high, price):
                    p.check_exposure(value)
                flows.append(dict(at=at, rate=rate, mark=price, cash=cash))
            valuations.append(dict(at=stamp+H-um.MS, mark=mark.close, equity=p.equity(mark.close)))
            if hours in HORIZONS:
                end = start+hours*H
                exit_ref = bars[end].open
                result = copy(p).close(end, exit_ref)
                outcomes.append(dict(hours=hours, start=start, end=end, reference=ref, exit_ref=exit_ref,
                                     quantity=qty, entry=p.entry, entry_fee=p.entry_fee,
                                     nominal=abs(qty)*ref, **asdict(result)))
        return outcomes, flows, valuations


def inference(values, months):
    if len(set(months)) < 2:
        return {}
    sums = np.bincount(months, weights=values, minlength=24)
    counts = np.bincount(months, minlength=24)
    draws = np.random.default_rng(1001).integers(0, 24, (10000, 24))
    n = counts[draws].sum(axis=1)
    means = sums[draws].sum(axis=1)[n > 0]/n[n > 0]
    low, high = np.quantile(means, [.00625, .99375])
    se = float(means.std(ddof=1))
    normal = NormalDist()
    z = normal.inv_cdf(.99375)
    power = normal.cdf(20/se-z) + normal.cdf(-20/se-z) if se else None
    return dict(lower=low, upper=high, se=se, power=power, mde80=(z+normal.inv_cdf(.8))*se if se else None,
                replicates=len(means))


def passes(row, annual):
    return (row["pairs"] >= 30 and row["months"] >= 12 and (row.get("power") or 0) >= .8
            and row["lower"] > 0 and row["paired_net"] > 0
            and all(x is not None and x > 0 for x in annual))


def observe(symbol, data, paid, tables):
    bars = data["klines"]
    points = calendar({t: b.close for t,b in bars.items()}, paid)
    for point in points:
        slot = point["slot"]
        point.update(symbol=symbol, payment_mark=paid[slot][2], event_ok=None, control_ok=None)
        tables["calendar"].append(point)
        if point["status"] not in ("matched", "unmatched"):
            continue
        for role, origin in (("event", slot), ("control", point["control"])):
            if origin is None:
                continue
            for side in (1, -1):
                trial = simulate(origin, side, bars, data["markPriceKlines"], paid)
                point[role+"_ok"] = trial is not None
                if trial is None:
                    break
                key = dict(symbol=symbol, event=slot, tail=point["tail"], regime=point["regime"],
                           role=role, origin=origin, side=side)
                for name, rows in zip(("positions", "funding", "marks"), trial, strict=True):
                    tables[name].extend(key | row for row in rows)


def summarize(tables):
    samples = defaultdict(dict)
    for r in tables["positions"]:
        key = r["symbol"], r["event"], r["hours"]
        samples[key][r["role"], r["side"]] = {
            k: float(r[k]*BPS/r["nominal"]) for k in ("gross", "fees", "slippage", "funding", "net")}
    for symbol in um.SYMBOLS:
        slots = [p for p in tables["calendar"] if p["symbol"] == symbol]
        for sign, side in (("positive", -1), ("negative", 1)):
            for hours in HORIZONS:
                annual = []
                for group in ("2023", "2024", "up", "down", "all"):
                    cohort = [p for p in slots if group in ("all", p["regime"], str(p["slot"].year))]
                    events = [p for p in cohort if p["tail"] == sign]
                    kept = [p for p in events if p["event_ok"] is not None]
                    valid = [p for p in kept if p["event_ok"]]
                    pairs = [p for p in valid if p["control_ok"]]
                    months = [(p["slot"].year-2023)*12+p["slot"].month-1 for p in pairs]

                    def bp(p, field="net", direction=side, role="event"):
                        return samples[symbol, p["slot"], hours][role, direction][field]

                    def mean(values):
                        return float(np.mean(values)) if values else None

                    excess = [bp(p)-bp(p, role="control") for p in pairs]
                    row = dict(symbol=symbol, tail=sign, hours=hours, group=group, slots=len(cohort),
                               extremes=len(events), frequency=len(events)/len(cohort) if cohort else None,
                               retained=len(kept), matched=sum(bool(p["control"]) for p in kept),
                               valid=len(valid), pairs=len(pairs), months=len(set(months)),
                               long_net=mean([bp(p, direction=1) for p in valid]),
                               short_net=mean([bp(p, direction=-1) for p in valid]),
                               long_minus_short=mean([bp(p, direction=1)-bp(p, direction=-1) for p in valid]),
                               paired_net=mean([bp(p) for p in pairs]),
                               control_net=mean([bp(p, role="control") for p in pairs]),
                               excess=mean(excess))
                    for field in ("gross", "fees", "slippage", "funding", "net"):
                        row[field] = mean([bp(p, field) for p in valid])
                    tables["summary"].append(row)
                    if group in ("2023", "2024"):
                        annual.append(row["excess"])
                    if group == "all" and hours == 8:
                        stats = dict.fromkeys(("lower", "upper", "se", "power", "mde80", "replicates"))
                        stats.update(inference(excess, months))
                        tables["primary"].append(row | stats | {"passes": passes(row | stats, annual)})


def run(output):
    protocol = PROTOCOL.read_bytes()
    if sha256(protocol).hexdigest() != PROTOCOL_HASH:
        raise ValueError("cambió el protocolo registrado")
    output.mkdir(parents=True, exist_ok=False)
    (output/"protocol.md").write_bytes(protocol)
    code = [Path("research")/f"{name}.py" for name in ("um", "study_0100")]
    code += [Path("src/quant_backtest")/f"{name}.py" for name in
             ("perpetual", "execution", "data", "binance_vision", "reporting")]
    _write_json(output/"registration.json", dict(
        version=__version__, python=python_version(), numpy=np.__version__, pandas=pd.__version__,
        protocol=PROTOCOL_HASH, code={p.as_posix(): sha256(p.read_bytes()).hexdigest() for p in code},
        sources=um.inventory()))
    tables = defaultdict(list)
    audits = {}
    for symbol in um.SYMBOLS:
        data, paid, audits[symbol] = um.load(symbol)
        observe(symbol, data, paid, tables)
    _write_json(output/"audit.json", audits)
    summarize(tables)
    for name, records in tables.items():
        if records:
            _write_csv(output/f"{name}.csv", list(records[0]), (list(row.values()) for row in records))
    print(output, {key: len(rows) for key, rows in tables.items()})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    run(parser.parse_args().output)
