"""Extensión del libro lineal. El predictor no decide cantidad, barreras ni límites."""
from decimal import Decimal as D, localcontext

import numpy as np

from quant_backtest.execution import ACCOUNTING_CONTEXT, BPS, ZERO
from ..futures.account import Account, COSTS, _run
from .contract import GRID, RECIPE
from .panel import origins
from .audit import reconcile

RISK = RECIPE["risk"]
CONTROL = dict(step=1, horizon=4, lookback=24, threshold=0, risk_bp=RISK["control_risk_bp"],
               gross_bp=RISK["control_gross_bp"], exit="time")


class RiskAccount(Account):
    def __init__(self, panel, scenario, rule):
        super().__init__(panel,scenario,False)
        self.rule = rule
        self.atr = panel.x[rule["step"],rule["lookback"]]["atr"]
        self.ceiling = D(rule["gross_bp"])/BPS

    def size(self, j, origin, value, target, unit, sign, ref):
        vol = D(str(self.atr[origin//self.rule["step"],j]))
        if not vol.is_finite() or vol < 0:
            raise ValueError("Volatilidad no válida.")
        if not vol:
            return ZERO, {}
        distance = max(D(RISK["min_distance_bp"]), D(RISK["atr_factor"])*vol)
        charge = unit*(distance+RISK["friction_bp"])/BPS
        size = min(target/unit, value*self.rule["risk_bp"]/BPS/charge)
        limits = dict(unit_risk=charge, max_before_scale=str(size), distance_bp=str(distance),
                      stop=None, target=None, ambiguous=False)
        if self.rule["exit"] == "atr":
            delta = sign*ref*distance/BPS
            limits.update(stop=str(ref-delta), target=str(ref+RISK["target_multiple"]*delta))
        return size, limits

    def allocation(self, value, gross, total, proposed):
        committed = sum((D(h.record["risk_usdt"]) for h in self.held.values()), ZERO)
        requested = sum(q*limits["unit_risk"] for _,_,_,_,q,_,limits in proposed)
        remaining = max(ZERO,value*RISK["joint_bp"]/BPS-committed)
        return min(D(1), remaining/requested, max(ZERO,self.ceiling*value-gross)/total)

    def exit_order(self, j, i, unwind, last):
        held = self.held[j]
        t = held.record
        if not unwind and t["stop"] is not None:
            bars = self.panel.markets[j].candles
            prior, opening = bars[i-1], bars[i].open
            long = held.position.quantity > 0
            stop, target = D(t["stop"]), D(t["target"])
            hit = prior.low <= stop if long else prior.high >= stop
            won = prior.high >= target if long else prior.low <= target
            worse = min if long else max
            if hit:
                t["ambiguous"] = won
                return "stop", worse(stop,opening)
            if won:
                return "objetivo", worse(target,opening)
            if (opening <= stop if long else opening >= stop):
                return "gap", opening
        return super().exit_order(j,i,unwind,last)


def simulate(panel, start, stop, predicted, rule, scenario, *, passive=False):
    step = rule["step"]
    if (scenario not in (*COSTS,"delay") or type(step) is not int or step not in (1,4)
            or type(rule["horizon"]) is not int or rule["horizon"] not in RECIPE["holding_hours"][str(step)]
            or any(type(rule[k]) is not int or rule[k] not in GRID[domain] for k,domain in (
                ("risk_bp","risk_bp"),("gross_bp","gross_bp"),("threshold","margins_bp"),("lookback","lookbacks")))
            or rule["exit"] not in GRID["exits"] or passive and rule != CONTROL
            or stop > len(panel.markets[0].candles) or not len(idx := origins(start,stop,step))
            or predicted is not None and (predicted.shape != (len(idx),len(panel.markets))
                                          or not np.isfinite(predicted).all())):
        raise ValueError("Ejecución fuera del contrato de ASD-03.")
    delay = RECIPE["delay_entry" if scenario == "delay" else "entry"]
    with localcontext(ACCOUNTING_CONTEXT):
        book = RiskAccount(panel,scenario,rule)
        data = _run(book,start,stop,predicted,rule["threshold"],delay,passive,
                    step=step,horizon=rule["horizon"],purge=RECIPE["purge_hours"])
        _extra(data)
        reconcile(panel,start,stop,predicted,rule,scenario,data,passive)
        return data


def _extra(data):
    m = data["metrics"]
    trades = data["trades"]
    amounts = [D(t["net"]) for t in trades]
    wins = sum((x for x in amounts if x > 0), ZERO)
    loss = -sum((x for x in amounts if x < 0), ZERO)
    longs = sum(D(t["qty"]) > 0 for t in trades)
    values = np.array([p[1] for p in data["curve"]])
    changes = values[1:]/values[:-1]-1
    duration = longest = 0
    for _,_,dd in data["curve"]:
        duration = duration+1 if dd > 0 else 0
        longest = max(duration,longest)
    money = {k+"_usdt":str(sum((D(t[k]) for t in trades),ZERO))
             for k in ("fees","spread","slippage","funding")}
    m.update(**money, long=longs, short=len(trades)-longs,
             ambiguities=sum(t["ambiguous"] for t in trades),
             profit_factor=float(wins/loss) if loss else None,
             volatility_hourly=float(changes.std(ddof=1)), drawdown_hours=longest,
             active_hours=_active(data), capital_end_usdt=data["path"][-1][4])


def _active(data):
    live = set()
    for t in data["trades"]:
        live.update(range(t["entry"],t["exit"],3600))
    return len(live)
