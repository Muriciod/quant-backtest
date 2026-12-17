"""Segunda contabilidad de ASD-02 sobre el registro. No invoca al motor ni vuelve a entrenar."""
from collections import Counter, defaultdict
from decimal import Decimal as D, localcontext, ROUND_FLOOR
from math import isclose

from quant_terminal.discovery.config import digest
from quant_terminal.discovery.futures.contract import grid, windows
from .audit_discovery_0270 import equal, require

TOL = D("1e-16")


def exact(actual, expected, field):
    require(abs(D(actual)-expected) <= TOL, field)


def _trade(panel, start, end, t, j, scenario, passive):
    market = panel.markets[j]
    epoch = int(market.candles[0].timestamp.timestamp())
    entry, exit_ = [(t[name]-epoch)//3600 for name in ("entry", "exit")]
    offset = 3 if scenario == "delay" else 2
    require(start+offset <= entry < exit_ < end and t["entry"] == epoch+entry*3600
            and t["exit"] == epoch+exit_*3600 and t["signal"] == epoch+(entry-offset+1)*3600,
            "el reloj de señal y ejecución")
    require(t["reason"] in ("vencimiento", "riesgo") and
            (t["reason"] == "riesgo" or exit_ == (end-1 if passive else entry+4)), "el vencimiento")
    a, b = market.candles[entry].open, market.candles[exit_].open
    q = D(t["qty"])
    require(q and (q*10**8) % 1 == 0, "el paso de cantidad")
    sign = 1 if q > 0 else -1
    fee, spread, slip = (8, 2, 4) if scenario == "adverse" else (0, 0, 0) if scenario == "free" else (5, 1, 1)
    nominal = abs(q)*(a+b)
    impact = D(sign)*(spread+slip)/10000
    buy, sell = a+a*impact, b-b*impact
    fees = abs(q)*fee/10000
    income, payments, times = D(0), [], []
    if scenario != "free":
        for i in range(entry//8*8, exit_+1, 8):
            p = panel.funding[j].get(i)
            if p and market.candles[entry].timestamp < p.at <= market.candles[exit_].timestamp:
                price = p.mark if p.mark else panel.marks[j][i].open
                flow = -q*p.rate*price
                payments.append((p, price, flow))
                times.append((i, p.at, flow))
                income += flow
    require(len(t["payments"]) == len(payments), "el número de pagos")
    for data, (p, price, flow) in zip(t["payments"], payments, strict=True):
        require(data["at"] == p.at.isoformat() and D(data["rate"]) == p.rate and D(data["mark"]) == price
                and data["proxy"] is (p.mark is None), "la procedencia del pago")
        exact(data["cash"], flow, "el flujo de financiación")
    details = dict(entry_ref=a, exit_ref=b, entry_fill=buy, exit_fill=sell, gross=q*(b-a),
                   entry_fee=fees*buy, exit_fee=fees*sell, fees=fees*(buy+sell),
                   spread=nominal*spread/10000, slippage=nominal*slip/10000, funding=income)
    details["net"] = details["gross"]+income-details["spread"]-details["slippage"]-details["fees"]
    for field, value in details.items():
        exact(t[field], value, field)
    return entry, exit_, q, details, times


def reconcile(panel, bounds, data, scenario, pred, threshold, passive=False):
    with localcontext() as ctx:
        ctx.prec = 48
        return _account(panel, *bounds, data, scenario, pred, threshold, passive)


def _account(panel, start, end, data, scenario, pred, threshold, passive):
    names = [m.symbol for m in panel.markets]
    n = len(names)
    offset = 3 if scenario == "delay" else 2
    trades, decisions = data["trades"], data["decisions"]
    require(len(decisions) == (1 if passive else end-start-4-offset)*n, "la cantidad de decisiones")
    entries, exits, payouts, totals = defaultdict(dict), defaultdict(list), defaultdict(Counter), Counter()
    sides = Counter(long=0, short=0, payments=0, scenarios=1, decisions=len(decisions))
    amounts, days = [], set()
    for k, t in enumerate(trades):
        j = names.index(t["asset"])
        entry, exit_, q, flows, payments = _trade(panel, start, end, t, j, scenario, passive)
        at = (entry-start-offset)*n+j
        require(t["decision"] == at and decisions[at] == k and j not in entries[entry], "la entrada única")
        entries[entry][j] = (t, q, flows)
        exits[exit_].append((j, q, flows))
        for i, when, flow in payments:
            payouts[i][when] += flow
        sides["long" if q > 0 else "short"] += 1
        sides["payments"] += len(payments)
        totals.update(flows)
        totals["executed"] += abs(q)*(flows["entry_fill"]+flows["exit_fill"])
        amounts.append(flows["net"])
        days.add(t["exit"]//86400)

    capital = cash = peak = D(10000)
    exposure = top = drop = D(0)
    live = {}
    frozen = False
    first_breach = None

    def value(i, close=False):
        nonlocal peak, top, drop, frozen, first_breach
        prices = {j: (panel.marks[j][i].close if close else panel.marks[j][i].open) for j in live}
        v = cash + sum(q*(prices[j]-price) for j,(q, price) in live.items())
        nominal = sum(abs(live[j][0])*v for j,v in prices.items())
        require(v > 0, "la solvencia")
        peak = max(peak, v)
        top, drop = max(top, nominal/v), max(drop, (peak-v)/peak)
        if not frozen and (nominal > v or drop >= D(".08")):
            first_breach = i
            frozen = True
        return v, nominal

    for i in range(start, end):
        when = panel.markets[0].candles[i].timestamp
        unwind = frozen
        value(i)
        payments = payouts.get(i, {})
        if when in payments:
            cash += payments[when]
            value(i)
        for j, q, record in exits.get(i, []):
            require(j in live and live.pop(j) == (q, record["entry_fill"]), "la posición al cierre")
            cash += record["net"]-record["funding"]+record["entry_fee"]
        require(not unwind or not live, "el cierre por riesgo")
        before, used = value(i)
        origin = i-offset
        orders = {}
        required = D(0)
        if start <= origin and i+4 < end and (not passive or origin == start):
            for j in range(n):
                idx = (origin-start)*n+j
                estimate = pred[idx] if pred is not None else None
                quote = panel.markets[j].candles[origin].quote_asset_volume
                veto = ("efectivo" if estimate is None else "empate" if estimate == 0 else
                        "margen" if abs(estimate) <= threshold+16 else "riesgo" if frozen else
                        "ocupada" if j in live else "liquidez" if quote < 2000000 else None)
                if veto:
                    require(decisions[idx] == veto, "el motivo de abstención")
                    continue
                sign = 1 if estimate > 0 else -1
                ref, mark = panel.markets[j].candles[i].open, panel.marks[j][i].open
                fee, impact = (8, 6) if scenario == "adverse" else (0, 0) if scenario == "free" else (5, 2)
                fill = ref*(10000+impact*sign)/10000
                unit = max(fill, ref, mark)
                size = min(before/(10 if passive else 5), quote/1000)/unit
                required += size*(unit+fill*fee/10000+max(0, sign*(fill-mark)))
                orders[j] = (idx, size, sign)
        batch = entries.get(i, {})
        if orders:
            fraction = min(D(1), max(D(0), before*98/100-used)/required)
            for j, (idx, size, sign) in orders.items():
                units = (size*fraction*10**8).to_integral_value(rounding=ROUND_FLOOR)/10**8
                if not units:
                    require(decisions[idx] == "capacidad", "el rechazo por redondeo")
                    continue
                require(j in batch, "el lote simultáneo")
                t, q, record = batch[j]
                exact(t["scale"], fraction, "el reparto proporcional")
                require(q == sign*units and j not in live, "la cantidad redondeada y el lado")
                live[j] = (q, record["entry_fill"])
                cash -= record["entry_fee"]
            value(i)
        require(batch.keys() <= orders.keys(), "la autorización del lote")
        for moment in sorted(payments):
            if moment > when:
                cash += payments[moment]
                value(i)
        equity, gross = value(i, True)
        exposure += gross/equity
        if "curve" in data:
            point = data["curve"][i-start+1]
            require(point[0] == int(when.timestamp())+3600, "el reloj de equity")
            equal(point[1], equity, "el equity horario")
            equal(point[2], 1-equity/peak, "la caída horaria")
        if "path" in data:
            path = data["path"][i-start]
            exact(path[4], equity, "la trayectoria de fondeo")
            require(path[5] == len(batch)+len(exits.get(i, [])), "las ejecuciones")

    m = data["metrics"]
    require(not live and m["count"] == len(trades) and m["days"] == len(days)
            and m.get("base_risk", m["risk"]) == frozen
            and bool(data["breaches"]) == frozen, "la actividad o el riesgo")
    if frozen:
        t = panel.markets[0].candles[first_breach].timestamp.timestamp()
        require(t <= data["breaches"][0]["at"] <= t+3600, "el instante de congelación")
    exact(m["net_usdt"], cash-capital, "el neto por caja")
    exact(m["net_usdt"], D(totals["net"]), "el neto por suma")
    exact(m["gross_usdt"], D(totals["gross"]), "el bruto")
    for k in ("fees", "spread", "slippage", "funding"):
        equal(m[k], totals[k], k)
    for field, val in dict(exposure=exposure/(end-start), drawdown=drop, max_exposure=top,
                           net=(cash-capital)/capital, turnover=totals["executed"]/capital,
                           costs=(totals["spread"]+totals["slippage"]+totals["fees"])/capital).items():
        equal(m[field], val, field)
    gains = [v for v in amounts if v > 0]
    equal(m["concentration"] or 0, max(gains)/sum(gains) if gains else 0, "la concentración")
    require(m["payments"] == sides["payments"], "los pagos")
    return sides


def _eligible(m):
    return m["count"] >= 6 and m["days"] >= 3 and not m["risk"] and (m["concentration"] or 0) <= .6


def check_row(panel, row):
    tally = Counter(fits=0, predictions=0)
    rule = row["rule"]
    bounds = windows(panel.config["design"], row["fold"])
    inside = row["stage"] == "internal"
    require(rule in grid(panel.config) or not inside and rule is None, "la receta")
    require([tuple(w["bounds"]) for w in row["windows"]] == list(bounds[:2] if inside else bounds[2:]),
            "el calendario")
    for w in row["windows"]:
        a, b = w["bounds"]
        pred = w["forecast"]
        if rule:
            info = w["fit"]
            last = int(panel.markets[0].candles[a-1].timestamp.timestamp())
            require(len(pred) == (b-a-6)*len(panel.markets) and info["last"][2] == last
                    and info["samples"] == (a-30)*len(panel.markets), "la purga")
            tally.update(fits=1, predictions=len(pred))
        else:
            require(pred is w["prediction"] is w["fit"] is None, "el efectivo sin predicción")
        threshold = rule["threshold"] if rule else 0
        for scenario in (("base", "adverse") if inside else ("base", "adverse", "free", "delay")):
            data = w if scenario == "base" else w["stress" if scenario == "adverse" else scenario]
            tally.update(reconcile(panel, (a,b), data, scenario, pred, threshold))
        m = w["metrics"]
        require(m["risk"] == (m["base_risk"] or w["stress"]["metrics"]["risk"]), "el riesgo de estrés")
        equal(m["adverse"], w["stress"]["metrics"]["net"], "el neto adverso")
        equal(m["excess"], m["net"]-m["reference"], "el exceso")
        if "benchmarks" in w:
            for passive, key in enumerate(("reference", "passive")):
                forecast = [100]*len(panel.markets) if passive else panel.x[a:b-6, :, 0].ravel()
                for s in ("base", "adverse"):
                    control = w["benchmarks"][key][s]
                    tally.update(reconcile(panel, (a,b), control, s, forecast, 0, bool(passive)))
                equal(m[key], w["benchmarks"][key]["base"]["metrics"]["net"], key)
    if not inside:
        m = row["metrics"]
        require(row["passes"] == (_eligible(m) and m["net"] > 0 and m["excess"] > 0), "los filtros exteriores")
    return tally


def recount(rows):
    require(len(rows) == 16 and {r["rule"]["number"] for r in rows} == set(range(1,17))
            and len({r["fold"] for r in rows}) == 1, "los 16 ensayos distintos")
    choices = []
    for row in rows:
        rule = row["rule"]
        size = len(rule["columns"])+(1 if rule["model"] == "ridge" else 3*rule["params"]["n_estimators"])
        a,b = [w["metrics"] for w in row["windows"]]
        x,y = [7000*m["net"]+3000*m["adverse"]-5000*m["reference"]-2500*m["drawdown"]-m["turnover"]
               for m in (a,b)]
        score = (x+y)/2-abs(x-y)/4-size/10
        valid = _eligible(a) and _eligible(b) and score > 0
        require(isclose(row["score"], score, abs_tol=1e-9, rel_tol=1e-12) and row["eligible"] == valid,
                "la puntuación o la elegibilidad")
        if valid:
            choices.append((-row["score"], size, rule["number"], rule))
    return min(choices)[-1] if choices else None


def audit(log, panel, checkpoint=None):
    require(log.events[-1]["kind"] == "completed" and log.slots["panel"]["hashes"] == panel.hashes
            and log.detail("panel")["clock"] == panel.clock and log.meta["config"] == panel.config,
            "el panel registrado")
    tally = Counter()
    fingerprints = {}
    for fold in range(3):
        chosen = log.slots[f"s{fold}"]
        rows = []
        for rule in grid(panel.config):
            if checkpoint:
                checkpoint()
            key = f'i{fold}-{rule["number"]}'
            event = log.slots[key]
            data = log.detail(key)
            require(event["seq"] < chosen["seq"] and event["row"] ==
                    {k:v for k,v in data.items() if k != "windows"} and data["rule"] == rule, "el orden interior")
            fingerprints[key] = event["sha"]
            tally.update(check_row(panel, data))
            rows.append({**event["row"], "windows":[{"metrics": w["metrics"]} for w in data["windows"]]})
            if len(rows) > 1:
                for i, w in enumerate(data["windows"]):
                    equal(w["metrics"]["reference"], rows[0]["windows"][i]["metrics"]["reference"], "el control")
        winner = recount(rows)
        if checkpoint:
            checkpoint()
        key = f"e{fold}"
        event = log.slots[key]
        first = min(e["seq"] for e in log.events if e["kind"] == "training" and e["trial"] == key)
        data = log.detail(key)
        require(chosen["seq"] < first < event["seq"] and winner == chosen["rule"] == data["rule"]
                and chosen["rule_sha"] == digest(winner) and event["row"] ==
                {k:v for k,v in data.items() if k != "windows"}, "la elección anterior al exterior")
        tally.update(check_row(panel, data))
        fingerprints[key] = event["sha"]
    require(digest(fingerprints) == log.result_hash and len(fingerprints) == 51, "las huellas")
    return dict(tally, result_hash=log.result_hash, trials=fingerprints)
