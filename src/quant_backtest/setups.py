"""Reglas registradas en docs/protocolo-0.7.0.md y docs/protocolo-0.8.0.md."""
from datetime import timedelta
from decimal import Decimal

from .context import Frame, Levels
from .data import Candle
from .sizing import Protection
from .strategies import Signal


def decision(name: str, bar: Candle, point: Frame, prior: Levels):
    remaining = 94 - (bar.timestamp.hour*4 + bar.timestamp.minute//15)
    if remaining <= 0 or not bar.volume:
        return Signal.HOLD
    if name == "A":
        enter = point.trend == 1 and point.daily.reclaim
    elif name == "B":
        enter = prior.low is not None and bar.low < prior.low < bar.close
    elif name == "C":
        enter = point.structure.event == "choch_up" and point.daily.reclaim
    elif name in ("D", "D0"):
        stop = point.structure.low
        if (point.trend != 1 or point.structure.direction != 1 or not point.daily.reclaim
                or stop is None or bar.low <= stop):
            return Signal.HOLD
        bars = min(32, remaining)
        if name == "D0":
            return Protection(stop, Decimal(2), bars)
        return Protection(stop, Decimal(2), bars, max_cost_r=Decimal(".25"), min_net_rr=Decimal("1.25"))
    else:
        raise ValueError("setup desconocido")
    return Protection(bar.low, Decimal(2), min(16, remaining)) if enter else Signal.HOLD


class Setup:
    def __init__(self, name, timed_frames):
        self.name = name
        self.points = iter(timed_frames)
        self.prior = Levels()

    def on_close(self, candle, account):
        timestamp, point = next(self.points)
        if timestamp != candle.timestamp or account.timestamp != timestamp + timedelta(minutes=15):
            raise ValueError("contexto desalineado con el reloj de 15m")
        previous, self.prior = self.prior, point.structure
        return Signal.HOLD if account.quantity else decision(self.name, candle, point, previous)
