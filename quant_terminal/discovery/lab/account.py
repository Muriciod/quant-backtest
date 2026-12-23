"""Una posición por saldo y pagos con el reloj real del contrato."""
from collections import Counter
from decimal import Decimal as D, ROUND_DOWN, localcontext

import numpy as np

from quant_backtest.execution import ACCOUNTING_CONTEXT, BPS, ZERO
from quant_backtest.perpetual import funding_cash
from ..config import ASSETS
from ..multi.margin import CAPITAL, QUANTUM, SPEC, maintenance
from .data import MINUTE


def number(x):
    return D(str(float(x)))


class Account:
    def __init__(self, rule, profile, scenario, *, initial=CAPITAL, passive=False):
        self.rule, self.profile = rule, profile
        self.passive = passive
        self.leverage = profile["leverage"]
        self.cross = profile["margin"] == "cross"
        if (type(self.leverage) is not int or self.leverage not in (1, 2, 3, 5, 10)
                or profile["margin"] not in ("cross", "isolated") or type(profile["variable"]) is not bool):
            raise ValueError("Perfil de margen no admitido.")
        self.ceiling = min(D(3), D(".75")*self.leverage) if profile["variable"] else D(".75")
        costs = SPEC["subhour_side_bp" if rule["step"] < 60 else "hourly_side_bp"]
        side = "base" if scenario == "slip" else scenario
        self.fee, self.spread, self.slip = [D(x)/BPS for x in costs[side]]
        if scenario == "slip":
            self.slip *= 2
        self.friction = self.spread+self.slip
        self.reserve = D(2*sum(costs["adverse"])+SPEC["gap_bp"])/BPS
        self.delay = SPEC["entry_delay_bars"][side]
        self.penalty = D(SPEC["liquidation_bp"][side])/BPS
        self.multiplier = SPEC["adverse_maintenance_multiplier"] if side == "adverse" else 1
        self.cash = self.peak = self.initial = initial
        self.drawdown = ZERO
        self.veto = Counter()
        self.trades = []
        self.frozen = False
        self.next_open = 0

    def mark(self, value, prior_peak=None):
        self.peak = max(value, self.peak)
        peak = self.peak if prior_peak is None else prior_peak
        self.drawdown = max(self.drawdown, (peak-value)/peak)
        if self.drawdown*BPS >= SPEC["freeze_bp"] or value <= 0:
            self.frozen = True

    def segment(self, frames, signals, payments, start, stop):
        """Rango [inicio, fin) en barras de un solo tramo común, sin rellenar."""
        if start >= stop or self.frozen:
            return
        r = self.rule
        order = [a for a in ASSETS if a in frames]
        bars = r["step"]*MINUTE
        n = len(frames[order[0]])
        if not 0 <= start < stop <= n:
            raise ValueError("Corte de cuenta inválido.")
        base = int(frames[order[0]].index[0].timestamp()*1000)
        sides = []
        arrays = {}
        for asset in order:
            frame, signal = frames[asset], signals[asset]
            if not frame.index.equals(frames[order[0]].index) or not frame.index.equals(signal.index):
                raise ValueError("Señales fuera de calendario.")
            sides.append(signal.long.to_numpy(dtype=np.int8)-signal.short.to_numpy(dtype=np.int8))
            arrays[asset] = {k: f[k].to_numpy() for f in (frame, signal) for k in f}
        if self.passive:
            # Una compra por compartimento hasta el último precio ejecutable del tramo.
            hold = stop-start-self.delay-1
            if hold > 0:
                asset = order[0]
                with localcontext(ACCOUNTING_CONTEXT):
                    self._trade(asset, arrays[asset], payments[asset], base, start, start+self.delay, 1, bars, hold)
            return
        end = stop-self.delay-r["hold"]
        if end <= start:
            return
        i, j = np.nonzero(np.column_stack(sides)[start:end])
        free = start
        with localcontext(ACCOUNTING_CONTEXT):
            for pos, (at, col) in enumerate(zip(i, j)):
                if self.frozen:
                    self.veto["riesgo"] += len(i)-pos
                    break
                signal = int(start+at)
                entry = signal+self.delay
                if entry < free or base+signal*bars < self.next_open:
                    self.veto["ocupada o espera"] += 1
                    continue
                asset = order[col]
                result = self._trade(asset, arrays[asset], payments[asset], base, signal, entry,
                                     int(sides[col][signal]), bars)
                if result is not None:
                    free = result+1
                    self.next_open = base+(result+r["cooldown"])*bars

    def _trade(self, asset, f, payments, base, sig, entry, side, bars, passive_hold=None):
        r = self.rule
        price = number(f["open"][entry])
        fill = price*(1+side*self.friction)
        mark = number(f["mark_open"][entry])
        low, high = ("low", "high") if side > 0 else ("high", "low")
        support, resistance = ("support", "resistance") if side > 0 else ("resistance", "support")
        distance = (number(f["atr"][sig])*D(str(r["atr_mult"])) if r["stop"] == "atr"
                    else side*(price-number(f[support][sig])))
        if not distance.is_finite() or distance <= 0:
            self.veto["stop inválido"] += 1
            return
        distance = max(distance, price*SPEC["min_distance_bp"]/BPS)
        stop = price-side*distance
        goal = (price+side*distance*D(str(r["reward"])) if r["target"] == "fixed"
                else number(f[resistance][sig]))
        if not goal.is_finite() or min(goal, stop) <= 0 or side*(goal-price) <= 0:
            self.veto["objetivo inválido"] += 1
            return
        initial = self.cash
        unit_risk = distance+price*self.reserve
        ref_price = max(price, fill, mark)
        scale = D(".5") if self.profile.get("volatility") and f["volatility"][sig] == "high" else D(1)
        limits = {
            "riesgo": initial*r["risk_bp"]*scale/BPS/unit_risk,
            "exposición": initial*self.ceiling/ref_price,
            "volumen": number(f["quote"][sig])*SPEC["participation_bp"]/BPS/ref_price,
            "margen": initial*(1-D(SPEC["reserve_bp"])/BPS)/(D(1)/self.leverage+2*(self.friction+self.fee))/ref_price,
        }
        binding = min(limits, key=limits.get)
        units = limits[binding].quantize(QUANTUM, rounding=ROUND_DOWN)
        if units <= 0:
            self.veto["sin volumen o margen"] += 1
            return
        q = units*side
        amount = units*fill
        margin, risk = amount/self.leverage, units*unit_risk
        fee = amount*self.fee
        spread, slip = units*price*self.spread, units*price*self.slip
        realized, funding, penalty, gross = ZERO, ZERO, ZERO, ZERO
        paid, exits = [], []
        at = base+entry*bars
        payment = int(np.searchsorted(payments[:, 0], at, side="right"))
        mfe, mae = ZERO, ZERO
        staged = None
        due = entry+r["hold"]
        ambiguous = 0

        def settle(clock, opening=None):
            nonlocal payment, funding, minimum
            floor = funding
            while payment < len(payments) and payments[payment, 0] <= clock:
                ts, rate, proxy = payments[payment]
                m = number(proxy)
                cash = funding_cash(q, number(rate), m)
                funding += cash
                floor = min(floor, funding)
                room = buffer(m)
                minimum = min(minimum, room)
                self.mark(initial+realized-fee+funding+q*(m-fill))
                paid.append(dict(at=int(ts), rate=str(rate), mark=str(proxy), cash=str(cash), qty=str(q), buffer=str(room)))
                payment += 1
                if room <= 0:
                    close(q, m if opening is None else opening, int(ts), "liquidación", funding_proxy=opening is None)
                    break
            return floor

        def buffer(m):
            collateral = initial+realized-fee if self.cross else abs(q)*fill/self.leverage
            value = abs(q)*m
            return (collateral+funding+q*(m-fill)-maintenance(value)*self.multiplier
                    -value*(self.penalty+self.fee+self.friction))

        def close(size, ref, clock, reason, funding_proxy=False):
            nonlocal q, fee, spread, slip, penalty, realized, gross
            out = ref*(1-side*self.friction)
            gross += size*(ref-price)
            realized += size*(out-fill)
            fee += abs(size)*out*self.fee
            spread += abs(size)*ref*self.spread
            slip += abs(size)*ref*self.slip
            if reason == "liquidación":
                penalty += abs(size)*out*self.penalty
            exits.append(dict(at=clock, qty=str(size), ref=str(ref), fill=str(out), reason=reason,
                              trigger=staged[1] if staged else None, trigger_level=str(staged[0]) if staged else None,
                              trigger_bar=clock-bars if staged else None, funding_proxy=funding_proxy))
            q -= size
            self.mark(initial+realized-fee+funding-penalty+q*(ref-fill))

        opening_buffer = buffer(mark)
        if opening_buffer <= 0:
            self.veto["margen inicial"] += 1
            return
        minimum = opening_buffer
        invalid = f["exit_long" if side > 0 else "exit_short"]
        initial_stop = stop
        if self.passive:
            due = entry+passive_hold
        for i in range(entry, due+1):
            clock = base+i*bars
            op, marking = number(f["open"][i]), number(f["mark_open"][i])
            settle(clock, op)
            if not q:
                break
            self.mark(initial+realized-fee+funding+q*(marking-fill))
            room = buffer(marking)
            minimum = min(minimum, room)
            if room <= 0:
                close(q, op, clock, "liquidación")
                break
            if not self.passive and side*(op-stop) <= 0:
                close(q, op, clock, "stop")
                break
            if staged is not None:
                level, reason = staged
                ref = min(op, level) if side > 0 else max(op, level)
                if reason != "parcial":
                    close(q, ref, clock, reason)
                    break
                size = (q/2).quantize(QUANTUM, rounding=ROUND_DOWN)
                if size:
                    close(size, ref, clock, reason)
                staged = None
            if i == due or self.frozen or (not self.passive and i-self.delay > sig and invalid[i-self.delay]):
                close(q, op, clock, "riesgo" if self.frozen else "vencimiento" if i == due else "invalidación")
                break
            if not self.passive and side*(op-goal) >= 0:
                close(q, goal, clock, "objetivo")
                break
            # No usar extremos ni pagos de una barra después de una salida en su apertura.
            prior_peak = self.peak
            floor = settle(clock+bars-1)
            if not q:
                break
            weak, strong = number(f[low][i]), number(f[high][i])
            worst = number(f["mark_"+low][i])
            room = buffer(worst)-(funding-floor)
            minimum = min(minimum, room)
            mae = min(mae, side*(weak-price)/distance)
            mfe = max(mfe, side*(strong-price)/distance)
            self.mark(initial+realized-fee+floor+q*(worst-fill), prior_peak)
            if room <= 0:
                ambiguous += 1
                close(q, weak, clock+bars-1, "liquidación")
                break
            # El extremo favorable sobrevivido solo sirve como pico para observaciones posteriores.
            best = number(f["mark_"+high][i])
            self.peak = max(self.peak, initial+realized-fee+floor+q*(best-fill))
            if self.passive:
                continue
            bad, good = side*(weak-stop) <= 0, side*(strong-goal) >= 0
            ambiguous += int(bad and good)
            if bad or good:
                staged = (stop, "stop") if bad else (goal, "objetivo")
            elif mfe >= 1 and r["partial"] and not exits:
                staged = (price+side*distance, "parcial")
            if bad or good:
                continue
            if r["breakeven"] and mfe >= 1:
                stop = price+side*max(side*(stop-price), ZERO)
            if r["trailing"]:
                stop = price+side*max(side*(stop-price), side*(strong-price)-distance)
        if q:
            raise ArithmeticError("Una posición quedó fuera de la ventana.")
        net = realized-fee+funding-penalty
        if abs(net-(gross-fee-spread-slip+funding-penalty)) > D("1e-16"):
            raise ArithmeticError("No concilian los flujos de la operación.")
        self.cash += net
        reason = exits[-1]["reason"]
        self.frozen |= reason == "liquidación"
        # Los recuentos de la vela de ejecución se conocen después de la orden.
        fills = [("entrada", entry)] + [("parcial" if e["reason"] == "parcial" else "salida",
                                          (e["at"]-base)//bars) for e in exits]
        uncertain = [role for role, idx in fills if f["quote"][idx] <= 0 or "count" in f and f["count"][idx] <= 0]
        self.trades.append(dict(asset=asset, side="long" if side > 0 else "short", signal=base+(sig+1)*bars,
            entry=at, exit=exits[-1]["at"], reason=reason, payments=paid, exits=exits, ambiguous=ambiguous,
            initial_stop=None if self.passive else str(initial_stop), initial_target=None if self.passive else str(goal),
            risk_scale=str(scale),
            binding_cap=binding, indeterminate=uncertain,
            regime=f["trend"][sig], volatility=f["volatility"][sig], leverage=self.leverage,
            **{k: str(v) for k, v in dict(qty=units*side, ref=price, fill=fill, margin=margin, nominal=amount,
               exposure=amount/initial, risk=risk, mm=maintenance(units*mark)*self.multiplier,
               buffer=minimum, distance_liq=opening_buffer/amount, gross=gross, fees=fee, spread=spread,
               slippage=slip, funding=funding, penalty=penalty, net=net, capital=self.cash,
               r=net/risk, mae=mae, mfe=mfe).items()}))
        return i
