"""Cuenta de ASD-06. Un saldo, una posición y pagos con el reloj real del contrato."""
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
    def __init__(self, rule, profile, scenario):
        self.rule, self.profile = rule, profile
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
        self.cash = self.peak = CAPITAL
        self.drawdown = ZERO
        self.veto = Counter()
        self.trades = []
        self.frozen = False
        self.next_open = 0

    def mark(self, value):
        self.peak = max(value, self.peak)
        self.drawdown = max(self.drawdown, (self.peak-value)/self.peak)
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

    def _trade(self, asset, f, payments, base, sig, entry, side, bars):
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
        cap = min(initial*self.ceiling, number(f["quote"][sig])*SPEC["participation_bp"]/BPS,
                  initial*(1-D(SPEC["reserve_bp"])/BPS)/(D(1)/self.leverage+2*(self.friction+self.fee)))
        units = min(initial*r["risk_bp"]/BPS/unit_risk, cap/max(price, fill, mark)).quantize(QUANTUM, rounding=ROUND_DOWN)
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

        def settle(clock):
            nonlocal payment, funding
            while payment < len(payments) and payments[payment, 0] <= clock:
                ts, rate, proxy = payments[payment]
                cash = funding_cash(q, number(rate), number(proxy))
                paid.append(dict(at=int(ts), rate=str(rate), mark=str(proxy), cash=str(cash), qty=str(q)))
                funding += cash
                payment += 1

        def buffer(m):
            collateral = initial+realized-fee if self.cross else abs(q)*fill/self.leverage
            value = abs(q)*m
            return (collateral+funding+q*(m-fill)-maintenance(value)*self.multiplier
                    -value*(self.penalty+self.fee+self.friction))

        def close(size, ref, clock, reason):
            nonlocal q, fee, spread, slip, penalty, realized, gross
            out = ref*(1-side*self.friction)
            gross += size*(ref-price)
            realized += size*(out-fill)
            fee += abs(size)*out*self.fee
            spread += abs(size)*ref*self.spread
            slip += abs(size)*ref*self.slip
            if reason == "liquidación":
                penalty += abs(size)*out*self.penalty
            exits.append(dict(at=clock, qty=str(size), ref=str(ref), fill=str(out), reason=reason))
            q -= size
            self.mark(initial+realized-fee+funding-penalty+q*(ref-fill))

        opening_buffer = buffer(mark)
        if opening_buffer <= 0:
            self.veto["margen inicial"] += 1
            return
        minimum = opening_buffer
        invalid = f["exit_long" if side > 0 else "exit_short"]
        for i in range(entry, due+1):
            clock = base+i*bars
            settle(clock)
            op, marking = number(f["open"][i]), number(f["mark_open"][i])
            self.mark(initial+realized-fee+funding+q*(marking-fill))
            room = buffer(marking)
            minimum = min(minimum, room)
            if room <= 0:
                close(q, op, clock, "liquidación")
                break
            if side*(op-stop) <= 0:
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
            if i == due or self.frozen or (i-self.delay > sig and invalid[i-self.delay]):
                close(q, op, clock, "riesgo" if self.frozen else "vencimiento" if i == due else "invalidación")
                break
            if side*(op-goal) >= 0:
                close(q, goal, clock, "objetivo")
                break
            # No usar extremos ni pagos de una barra después de una salida en su apertura.
            before = funding
            settle(clock+bars-1)
            weak, strong = number(f[low][i]), number(f[high][i])
            worst = number(f["mark_"+low][i])
            room = buffer(worst)-max(ZERO, funding-before)
            minimum = min(minimum, room)
            mae = min(mae, side*(weak-price)/distance)
            mfe = max(mfe, side*(strong-price)/distance)
            self.mark(initial+realized-fee+min(before, funding)+q*(worst-fill))
            if room <= 0:
                ambiguous += 1
                close(q, weak, clock+bars-1, "liquidación")
                break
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
        self.trades.append(dict(asset=asset, side="long" if side > 0 else "short", signal=base+(sig+1)*bars,
            entry=at, exit=exits[-1]["at"], reason=reason, payments=paid, exits=exits, ambiguous=ambiguous,
            regime=f["trend"][sig], volatility=f["volatility"][sig], leverage=self.leverage,
            **{k: str(v) for k, v in dict(qty=units*side, ref=price, fill=fill, margin=margin, nominal=amount,
               exposure=amount/initial, risk=risk, mm=maintenance(units*mark)*self.multiplier,
               buffer=minimum, distance_liq=opening_buffer/amount, gross=gross, fees=fee, spread=spread,
               slippage=slip, funding=funding, penalty=penalty, net=net, capital=self.cash,
               r=net/risk, mae=mae, mfe=mfe).items()}))
        return i
