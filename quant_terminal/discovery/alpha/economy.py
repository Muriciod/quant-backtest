"""ASD-04. Cuenta y reconciliación de ASD-03 con margen ampliado y DD sobre capital inicial."""
from decimal import Decimal as D, localcontext

import numpy as np

from quant_backtest.bootstrap import block_starts
from quant_backtest.execution import ACCOUNTING_CONTEXT
from ..adaptive.audit import reconcile
from ..adaptive.economy import RiskAccount, _extra
from ..adaptive.panel import origins
from ..futures.account import CAPITAL, COSTS, _run
from ..futures.funded import diagnose


class AlphaAccount(RiskAccount):
    peak_loss = D(0)

    def observe(self, i, at, moment):
        equity, gross = super().observe(i, at, moment)
        self.peak_loss = max(self.peak_loss, self.peak-equity)
        return equity, gross


def simulate(panel, start, stop, pred, rule, scenario):
    # Las reglas ya pasaron por validate_rule. El mismo libro recibe el nuevo margen en pb.
    step = rule["step"]
    n = len(origins(start, stop, step))
    if (scenario not in (*COSTS, "delay") or not n or stop > len(panel.opens)
            or pred is not None and (pred.shape != (n, len(panel.markets)) or not np.isfinite(pred).all())):
        raise ValueError("Predicción, escenario o intervalo inválido.")
    delay = 3 if scenario == "delay" else 2
    with localcontext(ACCOUNTING_CONTEXT):
        book = AlphaAccount(panel, scenario, rule)
        data = _run(book, start, stop, pred, rule["threshold"], delay, False,
                    step=step, horizon=rule["horizon"], purge=26)
        _extra(data)
        reconcile(panel, start, stop, pred, rule, scenario, data)
        data["metrics"]["drawdown_capital"] = float(book.peak_loss/CAPITAL)
    return data


def funded(path, settings=None):
    result = diagnose(path, settings)
    profile = result["profile"]
    static = CAPITAL*profile["floor_pct"]/100
    limit = CAPITAL*profile["daily_pct"]/100
    minimum, possible = [], []
    for at, initial, lower, proved, close, _ in path:
        if at % 86400 == 0:
            daily = D(initial)-limit
        high, low = min(D(proved), D(close)), min(D(lower), D(close))
        minimum.append((high-daily, high-static))
        possible.append((low-daily, low-static))
        if at == result["at"]:
            break
    for name, bounds in (("minimum", minimum), ("possible", possible)):
        result[name+"_daily_margin"] = float(min(v[0] for v in bounds))
        result[name+"_total_margin"] = float(min(v[1] for v in bounds))
    return result


def intervals(curve, controls, fold, spec):
    times = [p[0] for p in curve]
    if (not times or times[0] % 86400 or (len(times)-1) % 24
            or times != list(range(times[0], times[-1]+1, 3600))
            or any([p[0] for p in line] != times for line in controls.values())):
        raise ValueError("Remuestreo solo con días íntegros alineados.")
    def changes(line):
        return np.diff([p[1] for p in line[::24]])/float(CAPITAL)

    delta = changes(curve)
    names = ["net"] + ["excess" if k=="reference" else k for k in controls]
    data = np.column_stack([delta]+[delta-changes(path) for path in controls.values()])
    bands = {}
    for length in spec["days"]:
        if length >= len(delta):
            continue
        starts = block_starts(len(delta), length, spec["draws"], spec["seed"]+fold)
        offsets = (starts[:,:,None]+np.arange(length)).reshape(len(starts),-1)[:,:len(delta)]
        means = data[offsets].mean(axis=1)
        bands[str(length)] = dict(zip(names, np.percentile(means,spec["percentiles"],axis=0).T.tolist()))
    return bands
