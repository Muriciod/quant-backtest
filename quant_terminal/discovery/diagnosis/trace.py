"""Reconstrucción observacional de una ventana, sin guardar velas ni alimentar el ranking."""
from collections import Counter, defaultdict
from decimal import localcontext
from hashlib import sha256
from math import sqrt

import numpy as np

from ..adaptive.contract import first
from ..config import digest
from ..multi import composer as cp, margin
from ..multi.contract import ASSETS


class _ObservedBook(margin.Book):
    def __init__(self, *args):
        super().__init__(*args)
        self.rejected = defaultdict(Counter)
        self.accepted = Counter()
        self.hours = Counter()
        self.orders = sha256()
        self.positions = sha256()

    def enter(self, i, j, score, at):
        reason = super().enter(i, j, score, at)
        key = j, 1 if score > 0 else -1
        if reason:
            self.rejected[key][reason] += 1
        else:
            self.accepted[key] += 1
            self.orders.update(f"{at}|{j}|{self.held[j].q}\n".encode())
        return reason

    def close(self, j, ref, at, reason):
        p = self.held[j]
        self.positions.update(f"{p.entry}|{at}|{j}|{p.q}|{p.fill}\n".encode())
        self.hours[j, 1 if p.q > 0 else -1] += (at-p.entry)/3600
        super().close(j, ref, at, reason)


def _arms(panel, rule, start, end):
    step, family, trigger = rule["step"], rule["family"], rule["trigger"]
    n = cp.G["zone_life"] if trigger == "retest" else cp.G["setup_life"]-1
    x = {k: v[start-n:end] for k, v in panel.x[step].items()}
    setup = cp._setup(x, panel.frames[step]["close"][start-n:end], family)
    current = setup[n:]
    if trigger == "now":
        return current, current, current
    armed = current if trigger != "retest" else np.zeros_like(current)
    for i in range(1, n+1):
        armed = np.where(armed == 0, setup[n-i:len(setup)-i], armed)
    if trigger == "retest":
        armed = armed*((current == 0) & np.isfinite(x[family+"_lo"][n:]))
        triggered = x[family+"_retest"][n:]
    else:
        triggered = armed*(armed*x[trigger][n:] > 0)
    return current, armed, triggered


def explain(panel, rule, bounds, design):
    step = rule["step"]
    start, stop = (h*60//step for h in bounds)
    end = stop-cp.G["purge_hours"]*60//step
    slow = cp.G["context_minutes"][str(step)]
    epoch = int(first(design).timestamp())
    pred, _, info = cp.signals(panel, rule, start, stop)
    setup, armed, trigger = _arms(panel, rule, start, end)
    x = {k: v[start:end] for k, v in panel.x[step].items()}
    allowed = {"both": 0, "long": 1, "short": -1}[rule["side"]]
    assets = np.array([rule["asset"] in ("all", a) for a in ASSETS])
    masks = dict(trigger=trigger != 0, side=assets & ((armed == allowed) if allowed else (armed != 0)),
                 context=cp._context(panel, step, start, end, rule["context"], armed))
    for name in rule["confirm"]:
        v = x[{"volume": "relative", "macd": "histogram"}.get(name, name)]
        masks[name] = (v >= 1.2 if name == "volume" else (v-(50 if name == "rsi" else 0))*armed > 0)
    size = 10000*sqrt(rule["horizon"])*x["atr"]/panel.frames[step]["close"][start:end]
    raw = None
    if rule["model"] != "rule":
        raw = panel.cache[step, rule["horizon"], rule["model"], start, end][0]
    gross = raw*armed if raw is not None else size
    cost = cp.G["costs_bp"][str(step)]
    masks["model"] = gross > 0 if raw is not None else True
    masks["costs"] = gross-cost > rule["threshold"]
    current = armed.copy()
    stage = dict(setup=setup, armed=armed)
    for name, mask in masks.items():
        current = current*mask
        stage[name] = current
    primary = current*(gross-cost)
    secondary = np.zeros_like(primary)
    if rule["meta"] == "pair":
        alt = x["cross"]
        alt = alt*(alt == allowed) if allowed else alt
        alt = alt*cp._context(panel, step, start, end, "trend", alt)
        secondary = np.where(size-cost > rule["threshold"], (size-cost)*alt, 0.)
    selected = cp._combine(primary, secondary)
    if not np.array_equal(selected, pred[:end-start]):
        raise ArithmeticError("La traza no reproduce las señales del buscador.")
    with localcontext(margin.ACCOUNTING_CONTEXT):
        book = _ObservedBook(panel.frames[step], rule, "base", False, epoch)
        result = book.run(start, stop, pred)
    cells = []
    for j, asset in enumerate(ASSETS):
        for sign, side in ((1, "Long"), (-1, "Short")):
            stages = {k: int(np.count_nonzero(v[:, j] == sign)) for k, v in stage.items()}
            stages.update(secondary=int(np.sum(secondary[:, j]*sign > 0)),
                          opposed=int(np.sum((primary[:, j]*sign > 0) & (secondary[:, j]*sign < 0))),
                          selected=int(np.sum(selected[:, j]*sign > 0)), executed=book.accepted[j, sign])
            if not any(stages.values()):
                continue
            rates, excluded, overlap = {}, {}, {}
            prev = stages["armed"]
            potential = armed[:, j] == sign
            for name, mask in masks.items():
                n = stages[name]
                rates[name] = n/prev if prev else None
                excluded[name] = prev-n
                overlap[name] = int(np.sum(potential & ~np.broadcast_to(mask, armed.shape)[:, j]))
                prev = n
            rates["executed"] = stages["executed"]/stages["selected"] if stages["selected"] else None
            candidate = np.flatnonzero(selected[:, j]*sign > 0)
            if not len(candidate):
                candidate = np.flatnonzero(potential)
            example = None
            if len(candidate):
                i = int(candidate[0])
                bar = start+i
                example = dict(open=epoch+bar*step*60, available=epoch+(bar+1)*step*60,
                               context_available=epoch+((bar+1)*step//slow)*slow*60,
                               entry=epoch+(bar+2)*step*60, threshold_bp=cost+rule["threshold"],
                               raw_bp=float(raw[i, j]) if raw is not None else None,
                               expected_bp=float(selected[i, j]), gross_bp=float(gross[i, j]),
                               failed=[k for k, v in masks.items() if not np.broadcast_to(v,armed.shape)[i,j]])
            cells.append(dict(asset=asset, direction=side, stages=stages, rates=rates, first=excluded,
                              overlap=overlap, hours=book.hours[j,sign], example=example,
                              veto=dict(book.rejected[j,sign])))
    hashes = dict(rule=digest(rule), signals=sha256(pred.tobytes()).hexdigest(),
                  accepted=book.orders.hexdigest(), exposure=book.positions.hexdigest(),
                  pnl=digest(result["metrics"]["net_usdt"]))
    return dict(cells=cells, funnel=info["funnel"], trained_until=info["trained_until"], hashes=hashes,
                trajectory=result["trajectory"], metrics=result["metrics"])
