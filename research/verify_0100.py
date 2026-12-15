"""Contraste independiente de elegibilidad, referencias, flujos y valoración FRC-01."""
import argparse
import csv
from datetime import datetime
from decimal import Decimal as D, localcontext
from hashlib import sha256
import json
from math import isclose, log
from pathlib import Path
from statistics import NormalDist, mean, pstdev, stdev

import numpy as np

from . import um
from .um import H, MS


def check(condition, message):
    if not condition:
        raise ValueError(message)


def compare(first, second):
    check(not first.samefile(second), "se requieren corridas distintas")
    def hashes(folder):
        return {p.name: sha256(p.read_bytes()).digest() for p in folder.iterdir()}
    check(hashes(first) == hashes(second), "réplicas diferentes")


def read(folder, name):
    with (folder/f"{name}.csv").open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def eligible(points, prices, paid):
    controls, taken, picked = [], [], []
    expected = set()
    for row, (slot, (instant, rate, mark)) in zip(points, paid.items(), strict=True):
        sign = "negative" if rate*10000 <= -1 else "positive" if rate*10000 >= 3 else ""
        check((row["slot"], row["paid_at"], row["signal"], D(row["rate"]), row["tail"]) ==
              (slot.isoformat(), instant.isoformat(), (slot+H/2).isoformat(), rate, sign), slot)
        check(row["payment_mark"] == (str(mark) if mark else ""), slot)
        anchor = slot.replace(hour=0)
        match = None
        status = "warmup"
        if anchor >= um.START+169*H:
            history = [prices[anchor-i*H].close for i in range(169, 0, -1)]
            trend = "up" if history[-1] >= history[0] else "down"
            vol = pstdev(log(float(b/a)) for a,b in zip(history, history[1:]))
            check(trend == row["regime"] and isclose(vol, float(row["volatility"]), rel_tol=1e-10), slot)
            if (slot+25*H).month != slot.month:
                status = "boundary"
            elif not sign:
                status = "ordinary"
                if 0 <= rate*10000 <= 1:
                    controls.append((slot, trend, vol))
            elif picked and slot-picked[-1] <= 24*H:
                status = "overlap"
            else:
                picked.append(slot)
                options = [(abs(log(v/vol)), -t.timestamp(), t) for t, tr, v in controls
                           if (t.year, t.month, t.hour, tr) == (slot.year, slot.month, slot.hour, trend)
                           and slot-t > 24*H and max(v, vol) <= 1.5*min(v, vol)
                           and not any(abs(t-u) <= 24*H for u in taken)]
                status = "matched" if options else "unmatched"
                if options:
                    match = min(options)[2]
                    taken.append(match)
        check((row["status"], row["control"]) == (status, match.isoformat() if match else ""), slot)
        for role, origin in (("event", slot if status in ("matched","unmatched") else None), ("control", match)):
            ok = origin and all(paid[origin+i*H][2] is not None for i in (8,16,24))
            check(row[role+"_ok"] == (str(ok) if origin else ""), slot)
            if ok:
                expected.add((row["symbol"], slot, role, origin))
    return expected


def verify_stats(row, effects, months):
    fields = ("lower", "upper", "se", "power", "mde80", "replicates")
    if len(set(months)) < 2:
        check(not any(row[k] for k in fields), "inferencia sin soporte")
        return
    # Repetir los sorteos, ponderando cada par por las apariciones de su mes.
    indices = np.random.default_rng(1001).integers(24, size=(10000, 24))
    weights = np.array([np.bincount(draw, minlength=24)[months] for draw in indices])
    weights = weights[weights.sum(axis=1) > 0]
    means = np.average(np.broadcast_to(np.asarray(effects, dtype=float), weights.shape),
                       axis=1, weights=weights)
    se = stdev(means)
    z = NormalDist().inv_cdf(1-.05/8)
    lo, hi = np.percentile(means, [.625, 99.375])
    alt = NormalDist(20, se) if se else None
    power = alt.cdf(-z*se)+1-alt.cdf(z*se) if alt else None
    mde = se*(z+NormalDist().inv_cdf(.8)) if se else None
    for k, x in zip(fields, (lo,hi,se,power,mde,len(means)), strict=True):
        check(isclose(float(row[k]), x, abs_tol=1e-9) if x is not None else not row[k], k)


def verify(folder):
    with localcontext() as ctx:
        ctx.prec = 50
        _reconcile(folder)


def _reconcile(folder):
    reg = json.loads((folder/"registration.json").read_bytes())
    check(reg["sources"] == um.inventory(), "procedencia")
    for path, digest in reg["code"].items():
        check(sha256(Path(path).read_bytes()).hexdigest() == digest, path)
    check(sha256((folder/"protocol.md").read_bytes()).hexdigest() == reg["protocol"] ==
          sha256(Path("docs/protocolo-0.10.0.md").read_bytes()).hexdigest(), "protocolo")
    calendar = read(folder, "calendar")
    check(len(calendar) == 4386, "calendario")
    def keyed(name, field):
        records = read(folder, name)
        result = {(r["symbol"], datetime.fromisoformat(r["event"]), r["role"],
                   datetime.fromisoformat(r["origin"]), int(r["side"]), r[field]): r for r in records}
        check(len(result) == len(records), "duplicados "+name)
        return result

    positions, flows, marks = keyed("positions","hours"), keyed("funding","at"), keyed("marks","at")
    print(len(positions), "posiciones,", len(flows), "flujos,", len(marks), "valoraciones")
    returns = {}
    for symbol in um.SYMBOLS:
        series, paid, audit = um.load(symbol)
        check(audit == json.loads((folder/"audit.json").read_bytes())[symbol], "auditoría")
        prices = series["klines"]
        points = [r for r in calendar if r["symbol"] == symbol]
        for base in eligible(points, prices, paid):
            _, event, role, origin = base
            start = origin+H
            a = prices[start].open
            size = D(int(D(250000000000)/a))/10**8
            for side in (-1, 1):
                key = (*base, side)
                qty = side*size
                entry = a*(10000+side*2)/10000
                fee = entry*size/2000
                balance = 10000-fee
                cash = D(0)
                for i in range(1,25):
                    hour = origin+i*H
                    if hour in paid:
                        at, rate, mark = paid[hour]
                        flow = flows.pop((*key, at.isoformat()))
                        x = -mark*rate*qty
                        check((D(flow["mark"]), D(flow["rate"]), D(flow["cash"])) == (mark,rate,x), key)
                        balance += x
                        cash += x
                    val = marks.pop((*key, (hour+H-MS).isoformat()))
                    m = series["markPriceKlines"][hour].close
                    check(D(val["mark"]) == m and D(val["equity"]) == balance+(m-entry)*qty, key)
                    if i not in (4, 8, 24):
                        continue
                    end = start+i*H
                    b = prices[end].open
                    exit_price = b*(10000-side*2)/10000
                    cost = (entry+exit_price)*size/2000
                    slip = (a+b)*size/5000
                    net = (b-a)*qty+cash-cost-slip
                    r = positions.pop((*key, str(i)))
                    check((r["start"], r["end"]) == (start.isoformat(), end.isoformat()), key)
                    for field, value in dict(quantity=qty, entry=entry, exit=exit_price, reference=a,
                                             exit_ref=b, nominal=size*a, entry_fee=fee, gross=(b-a)*qty,
                                             fees=cost, slippage=slip, funding=cash, net=net).items():
                        check(D(r[field]) == value, (key, field))
                    returns[symbol,event,role,side,i] = net*10000/(a*size)
    check(not (positions or flows or marks), "registros extra")
    summary = read(folder, "summary")
    primary = read(folder, "primary")
    check(len(summary) == 60 and len(primary) == 4, "tablas incompletas")
    for r in summary+primary:
        symbol, sign, group = r["symbol"], r["tail"], r["group"]
        side = -1 if sign == "positive" else 1
        cohort = [p for p in calendar if p["symbol"] == symbol and group in ("all", p["regime"], p["slot"][:4])]
        events = [p for p in cohort if p["tail"] == sign]
        valid = [p for p in events if p["event_ok"] == "True"]
        pairs = [p for p in valid if p["control_ok"] == "True"]
        for field, count in dict(slots=len(cohort), extremes=len(events), valid=len(valid), pairs=len(pairs),
                                 retained=sum(bool(p["event_ok"]) for p in events),
                                 matched=sum(bool(p["control"]) for p in events),
                                 months=len({p["slot"][:7] for p in pairs})).items():
            check(int(r[field]) == count, (symbol,sign,field))
        def value(p, role="event"):
            return returns[symbol, datetime.fromisoformat(p["slot"]), role, side, int(r["hours"])]
        for field, xs in dict(net=[value(p) for p in valid], paired_net=[value(p) for p in pairs],
                              excess=[value(p)-value(p,"control") for p in pairs]).items():
            check(isclose(float(r[field]), mean(xs), abs_tol=1e-10) if xs else r[field] == "", field)
        if "passes" in r:
            dates = [datetime.fromisoformat(p["slot"]) for p in pairs]
            effects = [value(p)-value(p,"control") for p in pairs]
            months = [(t.year-2023)*12+t.month-1 for t in dates]
            verify_stats(r, effects, months)
            annual = [sum(x for t,x in zip(dates,effects) if t.year == year) for year in (2023,2024)]
            promote = (len(pairs) >= 30 and len(set(months)) >= 12 and float(r["power"] or 0) >= .8
                       and float(r["lower"]) > 0 and float(r["paired_net"]) > 0 and min(annual) > 0)
            check(r["passes"] == str(promote), "decisión")
    print("Calendario, controles, PnL, medias y réplica verificados")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    args = parser.parse_args()
    compare(args.first, args.second)
    verify(args.first)
