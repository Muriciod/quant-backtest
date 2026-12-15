"""Estudio de eventos sin estrategia, órdenes ni cuenta. Un tramo continuo por llamada."""

from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal, localcontext

from .engine import RESEARCH_END
from .execution import ACCOUNTING_CONTEXT
from .order_flow import STEP

CUTS = (Decimal("-.0025"), Decimal(0), Decimal(".0025"))
EXTREME = Decimal("-.6")
NEUTRAL = Decimal(".2")
EXIT = 5
RATES = {"gross": (0, 0, 0), "base": (10, 12, 5), "stress": (25, 25, 20)}


@dataclass(frozen=True)
class Event:
    index: int
    status: str
    control: int | None = None


def select(bars, features, labels):
    """Selección cronológica por estratos, sin recibir retornos de la ventana posterior."""
    used = set()
    controls = defaultdict(list)
    for i, (bar, flow) in enumerate(zip(bars, features, strict=True)):
        if flow.imbalance is None or flow.relative_volume is None or flow.relative_volume < 1:
            continue
        ts = bar.timestamp
        trend, vol, _ = labels[i//96]
        key = ts.year, ts.hour//6, trend, vol, bisect_right(CUTS, flow.displacement)
        if abs(flow.imbalance) <= NEUTRAL:
            controls[key].append(i)
            continue
        if flow.imbalance > EXTREME:
            continue
        if trend == "warmup":
            yield Event(i, "warmup")
        elif i+EXIT >= len(bars) or (ts+EXIT*STEP).year != ts.year:
            yield Event(i, "censored")
        elif i in used:
            yield Event(i, "overlap")
        else:
            used.update(range(i, i+EXIT+1))
            match = None
            for j in reversed(controls[key]):
                if i-j > 28*96:
                    break
                window = range(j, j+EXIT+1)
                if used.isdisjoint(window):
                    used.update(window)
                    match = j
                    break
            yield Event(i, "matched" if match is not None else "unmatched", match)


def outcome(bars, index):
    if index < 0 or index+EXIT >= len(bars):
        raise ValueError("horizonte incompleto")
    ts = bars[index].timestamp
    if (ts.utcoffset() != STEP*0 or ts + (EXIT+1)*STEP > RESEARCH_END
            or (ts+EXIT*STEP).year != ts.year
            or any(bars[index+j].timestamp != ts+j*STEP for j in range(1, EXIT+1))):
        raise ValueError("ventana discontinua o fuera del período")
    entry, exit_bar = bars[index+1], bars[index+EXIT]
    record = dict(entry=entry.timestamp.isoformat(), exit=exit_bar.timestamp.isoformat(),
                  entry_open=str(entry.open), exit_open=str(exit_bar.open))
    with localcontext(ACCOUNTING_CONTEXT):
        for name, (buy, sell, slip) in RATES.items():
            paid = entry.open*(10000+slip)*(10000+buy)
            received = exit_bar.open*(10000-slip)*(10000-sell)
            record[name+"_bp"] = float((received/paid-1)*10000)
    return record
