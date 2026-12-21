"""ASD-05. Cuenta one-way a marca, cantidades y flujos Decimal, sin conexión financiera."""
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal as D, ROUND_DOWN, localcontext
from hashlib import sha256
from itertools import groupby

import numpy as np

from quant_backtest.execution import ACCOUNTING_CONTEXT, BPS, ZERO
from quant_backtest.perpetual import funding_cash
from .contract import ASSETS, RECIPE


SPEC = RECIPE["margin"]
CAPITAL = D(SPEC["capital_usdt"])
QUANTUM = D(SPEC["quantum"])
FIRST, NEXT = SPEC["maintenance_bp"]
BRACKET = D(SPEC["bracket_usdt"])
PROFILE = SPEC["funded"]
FLOOR = CAPITAL * PROFILE["floor_pct"] / 100
DAILY = CAPITAL * PROFILE["daily_pct"] / 100
TARGET = CAPITAL * (100 + PROFILE["target_pct"]) / 100
FLOWS = ("gross", "fees", "spread", "slippage", "funding", "liquidation_fee", "net")


def maintenance(n):
    return (n * FIRST + max(ZERO, n-BRACKET) * (NEXT-FIRST)) / BPS


def _decimal(x):
    return D(str(float(x)))


@dataclass(slots=True)
class Position:
    q: D
    ref: D
    fill: D
    fee: D
    margin: D
    risk: D
    stop: D | None
    target: D | None
    entry: int
    due: int
    funding: D = ZERO
    payments: list = field(default_factory=list)
    buffer: D | None = None
    mark: D | None = None
    gap: bool = False
    ambiguous: bool = False
    uncertain: bool = False


class Book:
    def __init__(self, f, rule, scenario, detail, epoch):
        self.f, self.rule, self.scenario = f, rule, scenario
        self.detail, self.epoch = detail, epoch
        self.step = rule["step"]
        self.seconds = self.step * 60
        self.horizon = rule["horizon"]
        self.delay = SPEC["entry_delay_bars"][scenario]
        mode, self.leverage, gross, asset = SPEC["profiles"][rule["profile"]]
        self.isolated = mode == "isolated"
        self.ceiling, self.per_asset = D(gross)/BPS, D(asset)/BPS
        self.factor = D(SPEC["distance_atr"][rule["exit"]])
        costs = SPEC["subhour_side_bp" if self.step < 60 else "hourly_side_bp"]
        self.fee, self.spread, self.slip = (D(x)/BPS for x in costs[scenario])
        self.friction = self.spread + self.slip
        self.provision = D(2*sum(costs["adverse"])+SPEC["gap_bp"])/BPS
        self.penalty = D(SPEC["liquidation_bp"][scenario])/BPS
        self.reserve = self.penalty + self.friction + self.fee
        self.mult = SPEC["adverse_maintenance_multiplier"] if scenario == "adverse" else 1
        self.held = {}
        self.cash = self.peak = self.min_available = CAPITAL
        self.max_exposure = self.max_margin = self.max_mm = ZERO
        self.long_net = self.short_net = ZERO
        self.min_buffer = None
        self.freeze = self.insolvent = False
        self.drop = self.loss = self.max_risk = self.deficit = ZERO
        self.veto, self.daily = Counter(), Counter()
        self.totals = {k: ZERO for k in FLOWS}
        self.count = self.longs = self.liquidations = self.uncertain = 0
        self.ambiguities = self.gaps = self.near = self.payments = self.proxies = 0
        self.gains, self.trades, self.curve, self.events = [], [], [], []
        self.trajectory = sha256()
        self.fills = []
        self.days, self.funded, self.ambiguous_at = set(), None, None
        self.day_floor = CAPITAL - DAILY

    def observe(self, i, at, close=False):
        equity = self.cash
        gross = net = used = committed = mm = locked = ZERO
        marks = self.f["mark_close" if close else "mark_open"]
        for j, p in self.held.items():
            mark = _decimal(marks[i,j])
            n = p.q * mark
            gross += abs(n)
            net += n
            equity += p.q * (mark-p.fill)
            used += p.margin
            committed += p.risk
            locked += p.funding
            mm += maintenance(abs(n)) * self.mult
        self.peak = max(self.peak, equity)
        self.loss = max(self.loss, self.peak-equity)
        self.drop = max(self.drop, (self.peak-equity)/self.peak)
        self.low = min(self.low, equity)
        if self.detail and not self.funded and self.low <= max(self.day_floor, FLOOR):
            self.challenge(at, equity, False)
        self.insolvent |= equity <= 0
        if not self.freeze and self.drop * BPS >= SPEC["freeze_bp"]:
            self.freeze = True
            if self.detail:
                self.events.append(dict(at=at, reason="caída", equity=str(equity)))
        available = (self.cash-locked if self.isolated else equity) - used
        self.min_available = min(self.min_available, available)
        self.max_mm = max(self.max_mm, mm)
        self.max_margin = max(self.max_margin, used)
        self.max_risk = max(self.max_risk, committed)
        if equity > 0:
            self.max_exposure = max(self.max_exposure, gross/equity)
            self.long_net = max(self.long_net, net/equity)
            self.short_net = min(self.short_net, net/equity)
        return equity, gross, available, committed

    def enter(self, i, j, score, at):
        if self.freeze:
            return "riesgo"
        if j in self.held:
            return "ocupada"
        origin = i-self.delay
        vol = _decimal(self.f["atr"][origin,j])
        if not vol.is_finite() or vol <= 0:
            return "volatilidad"
        ref = _decimal(self.f["open"][i,j])
        mark = _decimal(self.f["mark_open"][i,j])
        distance = max(vol*self.factor, ref * SPEC["min_distance_bp"]/BPS)
        sign = 1 if score > 0 else -1
        stop = target = None
        if self.rule["exit"] != "time":
            stop = ref-sign*distance
            target = ref+sign*distance*SPEC["reward_risk"]
            if min(stop, target) <= 0:
                return "barrera"
        fill = ref*(1+sign*self.friction)
        unit = max(mark, ref, fill)
        equity, gross, available, committed = self.observe(i, at)
        if self.freeze:
            return "riesgo"
        loss = max(ZERO, sign*(fill-mark)) + self.fee*fill
        charge = distance + ref*self.provision
        remain = available-equity*SPEC["reserve_bp"]/BPS
        limits = {
            "margen": remain/(fill/self.leverage+loss+unit*(self.friction+self.fee)),
            "liquidez": _decimal(self.f["quote"][origin,j])*SPEC["participation_bp"]/BPS/unit,
            "exposición": min(equity*self.per_asset/unit,
                              (equity*self.ceiling-gross)/(unit+self.ceiling*loss)),
            "riesgo conjunto": min(equity*SPEC["risk_bp"]/BPS,
                                   equity*SPEC["joint_bp"]/BPS-committed)/charge,
        }
        limit = min(limits, key=limits.get)
        size = limits[limit].quantize(QUANTUM, rounding=ROUND_DOWN)
        if size <= 0:
            return limit
        q = sign*size
        initial, fee = size*fill/self.leverage, size*fill*self.fee
        if self.isolated and initial+q*(mark-fill) <= maintenance(size*mark)*self.mult + size*mark*self.reserve:
            return "margen"
        self.cash -= fee
        self.held[j] = Position(q, ref, fill, fee, initial, size*charge, stop, target, at, i+self.horizon)
        self.fills.append((j, self.held[j], "entrada", None))
        self.days.add(at//86400)
        self.longs += int(sign > 0)
        return None

    def fund(self, i, at, late):
        if self.scenario == "free":
            return {}
        due = []
        for j in self.held:
            if self.f["funding"][i,j]:
                delay = int(self.f["funding_delay_ms"][i,j])
                if bool(delay) == late:
                    due.append((delay, j))
        credits = {}
        for delay, group in groupby(sorted(due), key=lambda row: row[0]):
            for _, j in group:
                p = self.held[j]
                rate = _decimal(self.f["funding"][i,j])
                mark = _decimal(self.f["funding_mark"][i,j])
                proxy = not mark
                if proxy:
                    mark = _decimal(self.f["mark_open"][i,j])
                amount = funding_cash(p.q, rate, mark)
                self.cash += amount
                p.funding += amount
                self.payments += 1
                self.proxies += int(proxy)
                credits[j] = max(ZERO, amount)
                if self.detail:
                    p.payments.append(dict(at_ms=at*1000+delay, rate=str(rate), mark=str(mark),
                                           cash=str(amount), proxy=proxy))
            self.observe(i, at+delay/1000 if delay else at)
        return credits

    def close(self, j, ref, at, reason):
        p = self.held.pop(j)
        q = p.q
        liquidated = reason == "liquidación"
        fill = ref*(1-self.friction if q > 0 else 1+self.friction)
        nominal = abs(q)*fill
        fee = nominal*self.fee
        penalty = nominal*self.penalty if liquidated else ZERO
        realized = q*(fill-p.fill) - fee - penalty
        self.cash += realized
        net = realized + p.funding - p.fee
        self.trajectory.update(f"{j}|{p.entry}|{at}|{q}|{p.fill}|{fill}|{net}|{reason}\n".encode())
        deficit = max(ZERO, -p.margin-realized-p.funding) if self.isolated else ZERO
        self.deficit += deficit
        self.count += 1
        self.liquidations += int(liquidated)
        self.gaps += int(p.gap)
        self.ambiguities += int(p.ambiguous)
        self.freeze |= liquidated
        self.daily[at//86400] += net
        self.days.add(at//86400)
        if net > 0:
            self.gains.append(net)
        traded = abs(q)*(p.ref+ref)
        flows = (q*(ref-p.ref), p.fee+fee, traded*self.spread, traded*self.slip, p.funding, penalty, net)
        for key, value in zip(FLOWS, flows, strict=True):
            self.totals[key] += value
        record = None
        if self.detail:
            record = dict(asset=ASSETS[j]+"USDT", signal=p.entry-(self.delay-1)*self.seconds,
                          entry=p.entry, exit=at, qty=str(q), entry_ref=str(p.ref), entry_fill=str(p.fill),
                          exit_ref=str(ref), exit_fill=str(fill), entry_fee=str(p.fee), exit_fee=str(fee),
                          stop=str(p.stop) if p.stop else None, target=str(p.target) if p.target else None,
                          reason=reason, gap=p.gap, ambiguous=p.ambiguous, indeterminate=p.uncertain,
                          initial_margin=str(p.margin), risk_usdt=str(p.risk), deficit=str(deficit),
                          min_buffer=str(p.buffer), adverse_mark=str(p.mark), payments=p.payments)
            record.update({key: str(x) for key, x in zip(FLOWS, flows, strict=True)})
            self.trades.append(record)
        self.fills.append((j, p, "salida", record))

    def check_prints(self, i, end):
        # La ausencia de negociación se conoce al cierre. Invalida la evidencia sin reescribir órdenes.
        for j, p, side, record in self.fills:
            if self.f["quote"][i,j] == 0:
                p.uncertain = True
                if self.ambiguous_at is None:
                    self.ambiguous_at = end
                if self.detail:
                    self.events.append(dict(at=end, asset=ASSETS[j], reason=side+" sin negociación"))
            if side == "salida":
                self.uncertain += int(p.uncertain)
                if record:
                    record["indeterminate"] = p.uncertain
        self.fills.clear()

    def liquidate(self, i, at, credits=None):
        # Créditos diferidos y extremos de otros activos no garantizan cobertura simultánea.
        intra = credits is not None
        cash = self.cash - (sum(credits.values(), ZERO) if intra else ZERO)
        possible = cash
        gross = mm = ZERO
        rows = []
        for j, p in self.held.items():
            name = ("mark_low" if p.q > 0 else "mark_high") if intra else "mark_open"
            mark = _decimal(self.f[name][i,j])
            u = p.q*(mark-p.fill)
            n = abs(p.q)*mark
            req = maintenance(n)*self.mult
            own = p.margin+p.funding+u-req-n*self.reserve
            if intra:
                own -= credits.get(j, ZERO)
            rows.append((j, p, mark, own, n))
            possible += u
            gross += n
            mm += req
        near = False
        self.max_mm = max(self.max_mm, mm)
        for j, p, mark, own, n in rows:
            buffer = own if self.isolated else possible-mm-gross*self.reserve
            if p.buffer is None or buffer < p.buffer:
                p.buffer, p.mark = buffer, mark
            if self.min_buffer is None or buffer < self.min_buffer:
                self.min_buffer = buffer
            if buffer*BPS <= (n if self.isolated else gross)*SPEC["near_buffer_bp"]:
                near = True
            if buffer <= 0:
                p.uncertain |= bool(intra and ((j in credits if self.isolated else credits) or
                                               (not self.isolated and len(rows) > 1)))
                name = ("low" if p.q > 0 else "high") if intra else "open"
                ref = _decimal(self.f[name][i,j])
                p.gap = not intra
                if self.detail:
                    self.events.append(dict(at=at, asset=ASSETS[j], reason="liquidación",
                                            buffer=str(buffer), mark=str(mark), indeterminate=p.uncertain))
                self.close(j, ref, at, "liquidación")
        if intra and near:
            self.near += self.step
        if intra and self.detail:
            self.possible = min(self.possible, possible)
            if not credits:
                # En el peor instante de una posición, aun concediendo a todas las demás su mejor marca.
                spans = [abs(p.q)*(_decimal(self.f["mark_high"][i,j])-_decimal(self.f["mark_low"][i,j]))
                         for j, p, *_ in rows]
                self.low = min(self.low, possible+sum(spans)-max(spans))

    def exits(self, i, at):
        for j, p in list(self.held.items()):
            ref = _decimal(self.f["open"][i,j])
            if self.freeze:
                self.close(j, ref, at, "riesgo")
                continue
            if p.stop is not None:
                long = p.q > 0
                low, high = _decimal(self.f["low"][i-1,j]), _decimal(self.f["high"][i-1,j])
                hit = low <= p.stop if long else high >= p.stop
                won = high >= p.target if long else low <= p.target
                p.gap = ref < p.stop if long else ref > p.stop
                worse = min if long else max
                if hit or p.gap or won:
                    p.ambiguous = hit and won
                    reason = "stop" if hit else "gap" if p.gap else "objetivo"
                    self.close(j, worse(ref, p.stop if hit or p.gap else p.target), at, reason)
                    continue
            if i == p.due:
                self.close(j, ref, at, "vencimiento")

    def challenge(self, at, value, midnight):
        if not self.funded:
            floor = max(self.day_floor, FLOOR)
            if self.low <= floor:
                status, reason = "breach", "total" if self.low <= FLOOR else "diaria"
            else:
                status, reason = "pending", None
                if self.possible <= floor and self.ambiguous_at is None:
                    self.ambiguous_at = at
                if midnight and len(self.days) >= PROFILE["days"] and value >= TARGET:
                    status = "indeterminate" if self.ambiguous_at is not None else "met"
            if status != "pending":
                self.funded = dict(state=status, at=at, days=len(self.days), breach=reason,
                                   ambiguous=self.ambiguous_at, equity=float(value))
        if midnight:
            self.day_floor = value - DAILY

    def run(self, start, stop, pred):
        stamp = self.epoch + start*self.seconds
        if self.detail:
            self.curve.append([stamp, float(CAPITAL), 0.])
        rows = iter(np.flatnonzero(np.any(pred, axis=1)).tolist())
        nxt = next(rows, None)
        i, value = start, CAPITAL
        while i < stop:
            at = self.epoch + i*self.seconds
            self.low = self.possible = value
            if not self.held and (nxt is None or i < start+nxt+self.delay):
                boundary = stop if nxt is None else min(stop, start+nxt+self.delay)
                if self.detail:
                    boundary = min(boundary, i+(86400-at%86400)//self.seconds)
                i = boundary
            else:
                if self.held:
                    self.observe(i, at)
                    self.fund(i, at, False)
                    self.liquidate(i, at)
                    self.exits(i, at)
                    self.observe(i, at)
                if nxt is not None and i == start+nxt+self.delay:
                    scores = pred[nxt].tolist()
                    for j in sorted(range(len(scores)), key=lambda j: -abs(scores[j])):
                        if not scores[j]:
                            continue
                        reason = "frontera" if i+self.horizon >= stop else self.enter(i, j, scores[j], at)
                        if reason:
                            self.veto[reason] += 1
                    nxt = next(rows, None)
                    self.observe(i, at)
                if self.held:
                    credits = self.fund(i, at, True)
                    self.liquidate(i, at+self.seconds, credits)
                self.check_prints(i, at+self.seconds)
                i += 1
                value = self.observe(i-1, at+self.seconds, True)[0]
            if self.detail:
                end = self.epoch+i*self.seconds
                self.challenge(end, value, end%86400 == 0)
                if end%86400 == 0 or i == stop:
                    self.curve.append([end, float(value), float(1-value/self.peak)])
        if nxt is not None:
            self.veto["frontera"] += int(np.count_nonzero(pred[nxt:]))
        return self.result(self.epoch+stop*self.seconds)

    def result(self, end):
        t = self.totals
        costs = t["fees"]+t["spread"]+t["slippage"]+t["liquidation_fee"]
        net = self.cash-CAPITAL
        if self.held or max(abs(net-t["net"]), abs(net-t["gross"]-t["funding"]+costs)) > D("1e-16"):
            raise ArithmeticError("El saldo de futuros no concilia.")
        wins = sorted(self.gains, reverse=True)
        days = [x for x in self.daily.values() if x > 0]
        metrics = dict(net=float(net/CAPITAL), gross=float(t["gross"]/CAPITAL), costs=float(costs/CAPITAL),
                       capital_end_usdt=str(self.cash), count=self.count, days=len(self.daily),
                       long=self.longs, short=self.count-self.longs, drawdown=float(self.drop),
                       drawdown_capital=float(self.loss/CAPITAL), max_exposure=float(self.max_exposure),
                       max_net_exposure=float(max(self.long_net,-self.short_net)), max_margin=float(self.max_margin),
                       max_long_net=float(self.long_net), min_short_net=float(self.short_net),
                       min_available=float(self.min_available), max_maintenance=float(self.max_mm),
                       min_buffer=float(self.min_buffer) if self.min_buffer is not None else None,
                       max_risk_usdt=float(self.max_risk), deficit_usdt=str(self.deficit),
                       liquidations=self.liquidations, indeterminate=self.uncertain,
                       gaps=self.gaps, ambiguities=self.ambiguities, near_minutes=self.near,
                       risk=self.freeze, insolvent=self.insolvent, payments=self.payments, proxy_count=self.proxies,
                       concentration=float(sum(wins[:3])/sum(wins)) if wins else None,
                       day_concentration=float(max(days)/sum(days)) if days else None,
                       **{k+"_usdt": str(v) for k, v in t.items()})
        funded = self.funded or dict(state="pending" if self.ambiguous_at is None else "indeterminate",
                                     at=end, days=len(self.days), breach=None, ambiguous=self.ambiguous_at,
                                     equity=float(self.cash))
        return dict(metrics=metrics, trajectory=self.trajectory.hexdigest(), veto=dict(self.veto), trades=self.trades, curve=self.curve,
                    events=self.events, funded=funded if self.detail else None)


def simulate(frame, start, stop, pred, rule, scenario="base", detail=False, start_ms=0):
    step = rule["step"]
    if (step not in (5, 15, 60, 240) or scenario not in SPEC["entry_delay_bars"]
            or rule["profile"] not in SPEC["profiles"] or rule["exit"] not in SPEC["distance_atr"]
            or type(rule["horizon"]) is not int or not 0 < rule["horizon"]*step <= 1440
            or start_ms % (60000*step) or not 0 <= start < stop <= len(frame["open"])
            or pred.shape != (stop-start, len(ASSETS)) or not np.isfinite(pred).all()):
        raise ValueError("Ventana, señales o perfil de margen no admisibles.")
    if np.any(pred):
        for column in ("open", "high", "low", "close", "mark_open", "mark_high", "mark_low", "mark_close",
                       "quote", "funding", "funding_delay_ms", "funding_mark"):
            x = frame[column][start:stop]
            if (x.shape != pred.shape or not np.isfinite(x).all()
                    or (column == "funding" and np.any(abs(x) >= 1))
                    or (column == "funding_delay_ms" and (np.any(x >= 60000) or np.any(x != np.floor(x))))
                    or (column != "funding" and x.min() < 0)
                    or (column.startswith(("mark_", "open", "high", "low", "close")) and x.min() == 0)):
                raise ValueError("Precio, financiación o volumen inválido en " + column)
        for prefix in ("", "mark_"):
            a,h,l,c = (frame[prefix+k][start:stop] for k in ("open","high","low","close"))
            if np.any(l > np.minimum(a,c)) or np.any(h < np.maximum(a,c)):
                raise ValueError("Intervalo de precios incoherente.")
    with localcontext(ACCOUNTING_CONTEXT):
        result = Book(frame, rule, scenario, detail, start_ms//1000).run(start, stop, pred)
    if detail:
        verify(result, rule, scenario)
    return result


def verify(result, rule, scenario):
    """Verificación separada sobre el detalle persistido. No llama a Book ni a sus fórmulas."""
    def check(actual, expected):
        if abs(D(actual)-expected) > D("1e-16"):
            raise ArithmeticError("No concilia la reconstrucción del flujo de futuros.")

    with localcontext() as ctx:
        ctx.prec = 48
        short = rule["step"] < 60
        fee, spread, slip = (5, 2, 3) if short else (5, 1, 1)
        if scenario == "adverse":
            fee, spread, slip = (8, 4, 8) if short else (8, 2, 4)
        if scenario == "free":
            fee = spread = slip = 0
        penalty = 150 if scenario == "adverse" else 0 if scenario == "free" else 100
        totals = {k: ZERO for k in FLOWS}
        last = {}
        for t in result["trades"]:
            if not last.get(t["asset"], -1) <= t["entry"] < t["exit"]:
                raise ArithmeticError("Solapamiento de posiciones.")
            last[t["asset"]] = t["exit"]
            check(t["entry"]-t["signal"], (2 if scenario == "delay" else 1)*rule["step"]*60)
            q, a, b = map(D, (t["qty"], t["entry_ref"], t["exit_ref"]))
            sign = 1 if q > 0 else -1
            entry, exit = a*(10000+sign*(spread+slip))/10000, b*(10000-sign*(spread+slip))/10000
            check(t["entry_fill"], entry)
            check(t["exit_fill"], exit)
            check(t["initial_margin"], abs(q)*entry/SPEC["profiles"][rule["profile"]][1])
            check(t["entry_fee"], abs(q)*entry*fee/10000)
            check(t["exit_fee"], abs(q)*exit*fee/10000)
            funding = ZERO
            prev = t["entry"]*1000
            for payment in t["payments"]:
                if not prev < payment["at_ms"] <= t["exit"]*1000 or scenario == "free":
                    raise ArithmeticError("Pago de funding duplicado o fuera de la posición.")
                prev = payment["at_ms"]
                cash = -q*D(payment["mark"])*D(payment["rate"])
                check(payment["cash"], cash)
                funding += cash
            flows = dict(gross=q*(b-a), funding=funding, fees=abs(q)*(entry+exit)*fee/10000,
                         spread=abs(q)*(a+b)*spread/10000, slippage=abs(q)*(a+b)*slip/10000,
                         liquidation_fee=abs(q)*exit*penalty/10000 if t["reason"] == "liquidación" else ZERO)
            flows["net"] = q*(exit-entry)+funding-flows["fees"]-flows["liquidation_fee"]
            for k, v in flows.items():
                check(t[k], v)
                totals[k] += v
        for k, v in totals.items():
            check(result["metrics"][k+"_usdt"], v)
        check(result["metrics"]["capital_end_usdt"], 10000+totals["net"])
        check(result["metrics"]["count"], len(result["trades"]))
