"""Conciliación independiente sobre resultados guardados, sin volver a ajustar ni seleccionar."""
from collections import Counter
from decimal import Decimal, localcontext
from math import isclose
from statistics import fmean, pstdev

from quant_terminal.discovery.config import digest
from quant_terminal.discovery.journal import Journal


def require(ok, reason):
    if not ok:
        raise ValueError("No concilia "+reason)


def equal(a, b, label):
    require(isclose(float(a), float(b), abs_tol=1e-10, rel_tol=1e-12), label)


def reconcile(panel, bounds, sim, *, adverse=False, passive=False):
    """Recalcular desde las aperturas, con nominal y fricciones fijados por el protocolo."""
    start, end = bounds
    bars = end-start
    tick = int(panel.markets[0].interval.total_seconds())
    first = int(panel.markets[0].candles[start].timestamp.timestamp())
    slippage = Decimal(".0020" if adverse else ".0005")
    entry_fee = Decimal(".0025" if adverse else ".0010")
    exit_fee = Decimal(".0025" if adverse else ".0012")
    nominal = Decimal(1000)
    capital = Decimal(5000)*len(panel.markets)
    equity = [Decimal(0)]*(bars+1)
    fees = impact = gross = net = turnover = Decimal(0)
    open_bars = count = 0
    drops = []
    positives = []
    for market in panel.markets:
        candles = market.candles[start:end]
        orders = [o for o in sim["orders"] if o["asset"] == market.symbol]
        trades = [t for t in sim["trades"] if t["asset"] == market.symbol]
        require(len(orders) == 2*len(trades), "el recuento de órdenes")
        cash = peak = Decimal(5000)
        drop = Decimal(0)
        marks = [cash]*(bars+1)
        previous = -1
        for j,t in enumerate(trades):
            buy,sell = orders[2*j:2*j+2]
            a,b = (t["entry"]-first)//tick, (t["exit"]-first)//tick
            require(2 <= a < b < bars and a > previous, "la secuencia de la cuenta")
            require(b == (bars-1 if passive else a+panel.config["horizon"]), "el horizonte de salida")
            require(t["signal"] == buy["observed"] == first+(a-1)*tick and t["entry"] == first+a*tick
                    and t["exit"] == first+b*tick, "el desfase de señal")
            bar = candles[a-2]
            quote = bar.quote_asset_volume if bar.quote_asset_volume is not None else bar.close*bar.volume
            require(quote >= 1_000_000, "la liquidez mínima")
            quantity = nominal/(candles[a].open*(1+slippage))
            purchase = nominal*(1+entry_fee)
            proceeds = quantity*candles[b].open*(1-slippage)*(1-exit_fee)
            profit = proceeds-purchase
            before = quantity*(candles[b].open-candles[a].open)
            for side,o,at,mult,rate,num in (("buy",buy,a,1+slippage,entry_fee,2*j+1),
                                           ("sell",sell,b,1-slippage,exit_fee,2*j+2)):
                require(o["id"] == t[side] == num and o["side"] == side and o["status"] == "filled"
                        and o["at"] == o["submitted"] == first+at*tick, "la orden")
                price = candles[at].open*mult
                amount = price*quantity
                fee = amount*rate
                loss = quantity*candles[at].open*slippage
                for field,value in dict(reference=candles[at].open, price=price, quantity=quantity,
                                        notional=amount, fee=fee, impact=loss).items():
                    require(abs(Decimal(o[field])-value) < Decimal("1e-20"), field)
                turnover += amount
                fees += fee
                impact += loss
            for k,v in dict(gross=before, net=profit, costs=before-profit).items():
                equal(t[k], v, k)
            require(cash >= purchase and drop < Decimal(".08"), "el límite de capital o riesgo")
            for i in range(previous+1, b+1):
                value = cash if i < a else (cash+profit if i == b else cash-purchase+quantity*candles[i].close)
                peak = max(value, peak)
                drop = max(drop, 1-value/peak)
                marks[i+1] = value
            cash += profit
            previous = b
            gross += before
            net += profit
            if profit > 0:
                positives.append(profit)
            open_bars += b-a
            count += 1
        marks[previous+2:] = [cash]*(bars-previous-1)
        equity = [x+y for x,y in zip(equity,marks,strict=True)]
        drops.append(drop)
        equal(sim["metrics"]["account_drawdown"][market.symbol], drop, "caída por cuenta")
    require(count == len(sim["trades"]) and 2*count == len(sim["orders"]), "el universo de órdenes")
    peak = capital
    worst = Decimal(0)
    for i,(value, (time, recorded, drawdown)) in enumerate(zip(equity,sim["curve"],strict=True)):
        peak = max(peak, value)
        worst = max(worst, 1-value/peak)
        require(time == first+i*tick, "el calendario")
        equal(value, recorded, "la curva")
        equal(drawdown, 1-value/peak, "la caída")
    m = sim["metrics"]
    for k,v in dict(net=net/capital, gross=gross/capital, turnover=turnover/capital,
                    exposure=open_bars/(bars*len(panel.markets)), fees=fees, spread=impact/5,
                    slippage=impact*4/5, costs=(fees+impact)/capital, count=count, drawdown=worst).items():
        equal(m[k], v, k)
    equal(sum(sim["gross_days"]), gross/capital, "el bruto diario")
    if positives:
        equal(m["concentration"], max(positives)/sum(positives), "la concentración")
    else:
        require(m["concentration"] is None, "la ausencia de ganancias")
    return max(drops) >= Decimal(".08")


def check_row(panel, row):
    historical = panel.config["source"] == "asd"
    width = 24*(45 if historical else 8)
    first = 24*(140 if historical else 15) + width*row["fold"]
    inner = row["stage"] == "internal"
    offsets = (0, 1) if inner else (2,)
    require(len(row["windows"]) == len(offsets), "el número de períodos")
    n = len(panel.markets)
    span = 2+panel.config["horizon"]
    scores, allowed, passed = [], True, True
    count = orders = 0
    for offset,w in zip(offsets, row["windows"], strict=True):
        start = first+offset*width
        require(w["bounds"] == [start, start+width], "la partición")
        p,m = w["prediction"],w["metrics"]
        if row["rule"]:
            fit = w["fit"]
            require(fit["samples"] == n*(start-24-span) and fit["last"][-1] < w["curve"][0][0]
                    and fit["last"] == panel.clock[start-span-25] and fit["first"] == panel.clock[0]
                    and p["observations"] == n*(width-span), "la purga")
            if panel.config["target"] != "return":
                equal(p["constant"], .25, "la referencia constante")
        with localcontext() as ctx:
            ctx.prec = 45
            risk = reconcile(panel, w["bounds"], w)
            adverse = reconcile(panel, w["bounds"], w["stress"], adverse=True)
            for name, passive in w["benchmarks"].items():
                reconcile(panel, w["bounds"], passive, passive=True, adverse=name == "adverse")
        orders += sum(len(s["orders"]) for s in (w, w["stress"], *w["benchmarks"].values()))
        count += m["count"]
        require(m["risk"] == (risk or adverse) and w["stress"]["metrics"]["risk"] == adverse,
                "la protección en estrés")
        equal(m["passive"], w["benchmarks"]["base"]["metrics"]["net"], "la pasiva")
        equal(m["adverse"], w["stress"]["metrics"]["net"], "el neto adverso")
        equal(m["excess"], m["net"]-m["passive"], "el diferencial")
        allowed &= not m["risk"] and m["count"] >= 6
        passed &= (allowed and m["net"] >= .001 and m["excess"] >= .001 and m["adverse"] > 0
                   and (m["concentration"] or 0) <= .6 and bool(p) and p["error"] < p["constant"])
        scores.append(7000*m["net"] + 3000*m["adverse"] - 10000*max(0,m["passive"])
                      - 2500*m["drawdown"] - m["turnover"] - 10*m["exposure"])
    require(allowed == row["eligible"] and passed == row["passes"], "la clasificación")
    require(count == row["metrics"]["count"], "el número de operaciones")
    if inner:
        equal(row["score"], fmean(scores)-pstdev(scores)/2-row["rule"]["complexity"]/10, "el puntaje")
    return dict(count=count, orders=orders)


def audit(log: Journal, panel):
    require(log.events[-1]["kind"] == "completed" and log.meta["config"] == panel.config
            and log.slots["panel"]["hashes"] == panel.hashes and log.detail("panel")["clock"] == panel.clock,
            "la identidad del panel")
    trials = len(log.meta["grid"])
    require(len(log.slots) == 3*(trials+2)+1, "el número de registros")
    counts, decisions = Counter(), Counter()
    cuts = []
    for fold in range(3):
        rows = []
        selected = log.slots[f"s{fold}"]
        for i in range(1,trials+1):
            key = f"i{fold}-{i}"
            row = log.detail(key)
            require(log.slots[key]["seq"] < selected["seq"] and row["rule"] == log.meta["grid"][i-1],
                    "el orden de pruebas")
            counts.update(check_row(panel, row))
            rows.append(row)
        contenders = [r for r in rows if r["eligible"]]
        chosen = min(contenders, key=lambda r:(-r["score"],r["rule"]["complexity"],r["rule"]["number"]),
                     default=None)
        outside = log.detail(f"e{fold}")
        require(selected["seq"] < log.slots[f"e{fold}"]["seq"]
                and selected["rule"] == outside["rule"] == (chosen["rule"] if chosen else None),
                "la elección congelada")
        counts.update(check_row(panel, outside))
        hit = bool(chosen and chosen["passes"] and outside["passes"])
        require(hit == (outside["joint_state"] == "Candidato exploratorio"), "el cribado")
        for row in rows:
            decisions[outside["joint_state"] if row is chosen else row["state"]] += 1
        w = outside["windows"][0]
        cuts.append(dict(fold=fold, chosen=outside["rule"], eligible=len(contenders), state=outside["joint_state"],
                         score=chosen["score"] if chosen else None,
                         inside=chosen["metrics"] if chosen else None, metrics=w["metrics"],
                         prediction=w["prediction"], reasons=outside["reasons"]))
    require(sum(decisions.values()) == 3*trials and log.events[-1]["result_hash"] == log.result_hash,
            "la huella o el denominador")
    return dict(result_hash=log.result_hash, panel=digest(panel.hashes), decisions=dict(decisions),
                orders=counts["orders"], trades_base=counts["count"], cuts=cuts)
