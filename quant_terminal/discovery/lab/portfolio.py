"""Carteras de especialistas con capital y garantías separados desde el inicio."""
from collections import Counter
from decimal import Decimal as D, ROUND_DOWN

import numpy as np
import pandas as pd

from ..multi.margin import CAPITAL
from .account import Account


def allocate(frames, policy, cutoff):
    if policy not in ("equal", "inverse") or not frames:
        raise ValueError("Política de cartera inválida.")
    until = pd.Timestamp(cutoff, unit="ms", tz="UTC")
    weights = {}
    for asset, frame in frames.items():
        weight = D(1)
        if policy == "inverse":
            # Solo el último tramo anterior. Veinte retornos completos antes del corte.
            close = frame.loc[frame.index < until, "close"].tail(21)
            vol = close.pct_change(fill_method=None).std(ddof=0) if len(close) == 21 else None
            if not vol or not np.isfinite(vol):
                raise ValueError("Faltan 20 retornos previos para repartir riesgo.")
            weight /= D(str(vol))
        weights[asset] = weight
    total = sum(weights.values())
    amounts = {k:(CAPITAL*w/total).quantize(D(".00000001"), rounding=ROUND_DOWN) for k,w in weights.items()}
    amounts[next(reversed(amounts))] += CAPITAL-sum(amounts.values())
    if min(amounts.values()) <= 0:
        raise ValueError("Capital insuficiente por especialista.")
    return amounts


class Portfolio:
    """Una cuenta fija por contrato. El margen cruzado alcanza solo su propio saldo."""

    def __init__(self, rule, profile, scenario, budgets, passive=False):
        self.policy = profile.get("allocation", "equal")
        if sum(budgets.values()) != CAPITAL or set(budgets) != set(rule["assets"]):
            raise ValueError("La distribución no concilia con el universo y el saldo.")
        self.cells = {k:Account(rule, profile, scenario, initial=v, passive=passive) for k,v in budgets.items()}

    def segment(self, frames, signals, payments, start, stop):
        for k, account in self.cells.items():
            account.segment({k:frames[k]}, {k:signals[k]}, payments, start, stop)

    def reconcile(self):
        self.veto = Counter()
        self.cash = D(0)
        self.drawdown = D(0)
        self.trades = []
        accounts, events = {}, []
        for k, cell in self.cells.items():
            self.veto.update(cell.veto)
            self.cash += cell.cash
            # Cota conservadora también cuando los picos no son simultáneos.
            self.drawdown = max(self.drawdown, cell.drawdown)
            accounts[k] = dict(initial=str(cell.initial), final=str(cell.cash), count=len(cell.trades),
                               drawdown=float(cell.drawdown))
            for trade in cell.trades:
                events.append((trade["entry"], 1, k, trade))
                # Un cierre forzado en la propia apertura se contabiliza después de la entrada.
                events.append((trade["exit"], 2 if trade["exit"]==trade["entry"] else 0, k, trade))
        balance = CAPITAL
        active = {}
        nominal = margin = risk = maintenance = D(0)
        peak = 0
        for _, kind, k, trade in sorted(events, key=lambda e:e[:3]):
            if kind == 1:
                if k in active or balance <= 0:
                    raise ArithmeticError("Solapamiento o insolvencia de cartera.")
                active[k] = trade
                peak = max(peak, len(active))
                # Cotas al inicio. Un parcial no aumenta el riesgo comprometido.
                def ratio(field):
                    return sum(D(t[field]) for t in active.values())/balance
                risk = max(risk, ratio("risk"))
                nominal = max(nominal, ratio("nominal"))
                margin = max(margin, ratio("margin"))
                maintenance = max(maintenance, ratio("mm"))
            else:
                if active.pop(k) is not trade:
                    raise ArithmeticError("Cierre ajeno al compartimento.")
                self.trades.append(trade)
                balance += D(trade["net"])
                trade["portfolio_capital"] = str(balance)
        if active or abs(balance-self.cash) > D("1e-12") or margin > 1 or risk > D(".00250000001"):
            raise ArithmeticError("No concilian capital, margen o riesgo de la cartera.")
        return dict(policy=self.policy, accounts=accounts, peak_positions=peak,
                    worst_joint_risk=float(risk), peak_initial_margin=float(margin),
                    peak_initial_maintenance=float(maintenance), peak_nominal=float(nominal),
                    solvent=all(x.cash>0 for x in self.cells.values()))
