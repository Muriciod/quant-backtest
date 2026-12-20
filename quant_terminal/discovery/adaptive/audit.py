"""Comprobación independiente con 48 cifras. No invoca al simulador ni al predictor."""
from collections import Counter, defaultdict
from decimal import Decimal as D, ROUND_FLOOR, localcontext
from math import isclose


def _require(ok, what):
    if not ok:
        raise ArithmeticError("No concilia " + what + ".")


def _exact(actual, expected, what):
    _require(abs(D(actual)-expected) <= D("1e-16"),what)


def _exit(bars, entry, due, stop, target, direction, frozen):
    # Reconstrucción por primera hora de toque, sin consultar el desenlace posterior.
    for i in range(entry+1, due+1):
        opening = bars[i].open
        if frozen is not None and i > frozen:
            return i, opening, "riesgo", False
        if stop is not None:
            bar = bars[i-1]
            low, high = sorted([direction*bar.high,direction*bar.low])
            if low <= direction*stop:
                return i, direction*min(direction*stop,direction*opening), "stop", high >= direction*target
            if high >= direction*target:
                return i, direction*min(direction*target,direction*opening), "objetivo", False
            if direction*opening <= direction*stop:
                return i, opening, "gap", False
    return due, bars[due].open, "vencimiento", False


def reconcile(panel, start, end, pred, rule, scenario, data, passive=False):
    with localcontext() as ctx:
        ctx.prec = 48
        _replay(panel,start,end,pred,rule,scenario,data,passive)


def _replay(panel,start,end,pred,rule,scenario,data,passive):
    fee,spread,slip = (8,2,4) if scenario == "adverse" else (0,0,0) if scenario == "free" else (5,1,1)
    offset = 3 if scenario == "delay" else 2
    step, h = rule["step"],rule["horizon"]
    bars = [m.candles for m in panel.markets]
    epoch = int(bars[0][0].timestamp.timestamp())
    cash = peak = D(10000)
    max_exposure = drop = D(0)
    totals = Counter()
    held = {}
    trades, decisions = data["trades"], data["decisions"]
    frozen = None
    count = pointer = 0

    def mark(i, close=False):
        nonlocal peak, max_exposure, drop, frozen
        equity = cash
        nominal = D(0)
        for j,(q,fill,*_) in held.items():
            b = panel.marks[j][i]
            price = b.close if close else b.open
            equity += q*(price-fill)
            nominal += abs(q)*price
        _require(equity > 0,"la solvencia")
        peak = max(peak,equity)
        max_exposure = max(max_exposure,nominal/equity)
        drop = max(drop,(peak-equity)/peak)
        if frozen is None and (nominal > equity or 100*equity <= 92*peak):
            frozen = i
        return equity,nominal

    def funding(i, simultaneous):
        nonlocal cash
        if scenario == "free":
            return
        payments = defaultdict(list)
        for j in held:
            pay = panel.funding[j].get(i)
            if pay and (pay.at == bars[j][i].timestamp) == simultaneous:
                payments[pay.at].append((j,pay))
        for at, group in sorted(payments.items()):
            for j,pay in group:
                q,_,_,_,_,_,history = held[j]
                price = panel.marks[j][i].open if pay.mark is None else pay.mark
                amount = -q*price*pay.rate
                history.append((at.isoformat(),pay.rate,price,pay.mark is None,amount))
                cash += amount
            mark(i)

    for i in range(start,end):
        mark(i)
        funding(i,True)
        for j, (q,fill,risk,entry,t,levels,history) in list(held.items()):
            if t["exit"] != epoch+3600*i:
                continue
            sign = 1 if q > 0 else -1
            due = end-1 if passive else entry+h
            exit_i,ref,reason,ambiguous = _exit(bars[j],entry,due,*levels,sign,frozen)
            _require(exit_i == i and t["reason"] == reason and t["ambiguous"] == ambiguous,"la salida")
            a = bars[j][entry].open
            sell = ref*(10000-sign*(spread+slip))/10000
            qty = abs(q)
            amounts = dict(entry_ref=a,entry_fill=fill,exit_ref=ref,exit_fill=sell,
                           entry_fee=qty*fill*fee/10000, exit_fee=qty*sell*fee/10000,
                           spread=qty*(a+ref)*spread/10000,slippage=qty*(a+ref)*slip/10000,
                           gross=q*(ref-a),funding=sum((v[-1] for v in history),D(0)))
            amounts["fees"] = amounts["entry_fee"]+amounts["exit_fee"]
            amounts["net"] = q*(sell-fill)+amounts["funding"]-amounts["fees"]
            for k,v in amounts.items():
                _exact(t[k],v,k)
            _require(len(history)==len(t["payments"]),"la cantidad de pagos")
            for expected,paid in zip(history,t["payments"],strict=True):
                _require((paid["at"],D(paid["rate"]),D(paid["mark"]),paid["proxy"])==expected[:4],"el pago")
                _exact(paid["cash"],expected[-1],"la financiación")
            totals.update(amounts)
            cash += q*(sell-fill)-amounts["exit_fee"]
            del held[j]
        _require(frozen is None or frozen == i or not held,"el freno")
        equity,used = mark(i)
        o = i-offset
        if start <= o < end-26 and (o+1)%step == 0 and i+h < end and (not passive or o==start):
            orders = []
            needed = requested = D(0)
            for j,market in enumerate(panel.markets):
                code = decisions[pointer]
                pointer += 1
                score = None if pred is None else pred[(o-start)//step,j]
                quote = bars[j][o].quote_asset_volume
                atr = D(str(panel.x[step,rule["lookback"]]["atr"][o//step,j]))
                veto = ("efectivo" if score is None else "empate" if score == 0 else
                        "margen" if abs(score) <= 16+rule["threshold"] else "riesgo" if frozen is not None else
                        "ocupada" if j in held else "liquidez" if quote < 2000000 else "volatilidad" if not atr else None)
                if veto:
                    _require(code == veto,"la abstención")
                    continue
                sign = 1 if score > 0 else -1
                ref = bars[j][i].open
                price = panel.marks[j][i].open
                fill = ref*(10000+sign*(spread+slip))/10000
                basis = max(ref,fill,price)
                distance = max(D(100),atr*3/2)
                charge = basis*(distance+30)/10000
                size = min(equity/5,quote/1000,equity*rule["risk_bp"]/(distance+30))/basis
                needed += size*(basis+fill*fee/10000+max(0,sign*(fill-price)))
                requested += size*charge
                levels = ((ref*(10000-sign*distance)/10000,ref*(10000+2*sign*distance)/10000)
                          if rule["exit"] == "atr" else (None,None))
                orders.append((j,code,pointer-1,sign,size,charge,fill,levels))
            if orders:
                remaining = equity/100-sum(v[2] for v in held.values())
                scale = max(D(0),min(D(1),remaining/requested,(equity*rule["gross_bp"]/10000-used)/needed))
                for j,code,k,sign,size,charge,fill,levels in orders:
                    qty = (size*scale*10**8).to_integral_value(rounding=ROUND_FLOOR)/10**8
                    if not qty:
                        _require(code == "capacidad","el redondeo")
                        continue
                    _require(type(code) is int and 0 <= code < len(trades),"el índice de ejecución")
                    t = trades[code]
                    _require(t["asset"] == panel.markets[j].symbol and t["decision"] == k
                             and t["signal"] == epoch+3600*(o+1) and t["entry"] == epoch+3600*i
                             and D(t["qty"]) == sign*qty and D(t["authorized"]) == qty,"la autorización")
                    _exact(t["scale"],scale,"el reparto")
                    _exact(t["risk_usdt"],qty*charge,"el riesgo individual")
                    for name,level in zip(("stop","target"),levels,strict=True):
                        if level is None:
                            _require(t[name] is None,name)
                        else:
                            _exact(t[name],level,name)
                    cash -= qty*fill*fee/10000
                    held[j] = sign*qty,fill,qty*charge,i,t,levels,[]
                    count += 1
                mark(i)
        funding(i,False)
        value,_ = mark(i,True)
        _exact(data["path"][i-start][4],value,"el patrimonio horario")
        _require(isclose(data["curve"][i-start+1][1],float(value),abs_tol=1e-10,rel_tol=1e-13),"la curva")

    m = data["metrics"]
    _require(not held and count == len(trades) == m["count"] and pointer == len(decisions),"la actividad")
    _require(bool(data["breaches"]) == (frozen is not None),"el riesgo")
    _exact(m["net_usdt"],cash-10000,"la caja")
    for k in ("net","gross","fees","funding","spread","slippage"):
        _exact(m[k+"_usdt"],totals[k],k)
    _require(isclose(m["max_exposure"],max_exposure,abs_tol=1e-13)
             and isclose(m["drawdown"],drop,abs_tol=1e-13),"la exposición o caída")
