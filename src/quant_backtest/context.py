"""Marcos UTC cerrados, estructura confirmada y VWAP de sesión."""
from collections import deque
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal, localcontext

from .data import Candle, MarketData
from .engine import RESEARCH_END
from .execution import ACCOUNTING_CONTEXT, ZERO, positive_amount


@dataclass(frozen=True, slots=True)
class Levels:
    high: Decimal | None = None
    low: Decimal | None = None
    high_kind: str | None = None
    low_kind: str | None = None
    event: str | None = None
    sweep: str | None = None
    direction: int = 0


class Structure:
    def __init__(self, width=2, interval=timedelta(hours=1)):
        if type(width) is not int or width < 1:
            raise ValueError("ancho de pivote inválido")
        if interval <= timedelta(0):
            raise ValueError("intervalo inválido")
        self.interval = interval
        self.window = deque(maxlen=2*width+1)
        self.width = width
        self.high = self.low = self.last_high = self.last_low = None
        self.direction = 0

    def update(self, bar: Candle) -> Levels:
        if (bar.timestamp.utcoffset() != timedelta(0) or bar.timestamp+self.interval > RESEARCH_END
                or (self.window and bar.timestamp != self.window[-1].timestamp+self.interval)):
            raise ValueError("estructura fuera de la serie UTC continua anterior a 2025")
        event = sweep = high_kind = low_kind = None
        above = self.high is not None and bar.high > self.high
        below = self.low is not None and bar.low < self.low
        if above and bar.close > self.high:
            event = "choch_up" if self.direction < 0 else "bos_up"
            self.direction, self.high = 1, None
        elif above and bar.close < self.high:
            sweep = "high"
        if below and bar.close < self.low:
            event = "choch_down" if self.direction > 0 else "bos_down"
            self.direction, self.low = -1, None
        elif below and bar.close > self.low:
            sweep = "both" if sweep else "low"

        self.window.append(bar)
        if len(self.window) == self.window.maxlen:
            pivot = self.window[self.width]
            others = [c for i, c in enumerate(self.window) if i != self.width]
            if all(pivot.high > c.high for c in others):
                high_kind = "SH" if self.last_high is None else (
                    "HH" if pivot.high > self.last_high else "LH" if pivot.high < self.last_high else "EQH")
                self.high = self.last_high = pivot.high
            if all(pivot.low < c.low for c in others):
                low_kind = "SL" if self.last_low is None else (
                    "HL" if pivot.low > self.last_low else "LL" if pivot.low < self.last_low else "EQL")
                self.low = self.last_low = pivot.low
        return Levels(self.high, self.low, high_kind, low_kind, event, sweep, self.direction)


@dataclass(frozen=True, slots=True)
class VWAP:
    source: str
    value: Decimal | None = None
    deviation_pct: Decimal | None = None
    lower: Decimal | None = None
    upper: Decimal | None = None
    cross: str | None = None
    reclaim: bool = False


class _Session:
    def __init__(self, bands):
        self.bands = positive_amount(bands, "bands")
        self.key = None

    def update(self, key, bar):
        source = "typical" if bar.quote_asset_volume is None else "traded"
        if key != self.key:
            self.key, self.source = key, source
            self.base = self.quote = self.second = ZERO
            self.previous = None
        if self.source != source:
            raise ValueError("mezcla de fuentes de VWAP")
        if bar.volume:
            quote = (bar.volume * (bar.high + bar.low + bar.close) / 3
                     if source == "typical" else bar.quote_asset_volume)
            if quote <= 0 or not bar.low <= quote/bar.volume <= bar.high:
                raise ValueError("VWAP de vela fuera de rango")
            self.base += bar.volume
            self.quote += quote
            self.second += quote**2 / bar.volume
        elif bar.quote_asset_volume:
            raise ValueError("volumen cotizado sin volumen base")
        if not self.base:
            return VWAP(source)
        value = self.quote/self.base
        radius = self.bands * max(ZERO, self.second/self.base - value**2).sqrt()
        diff = bar.close - value
        cross = None
        if self.previous is not None and bar.volume:
            if self.previous <= 0 < diff:
                cross = "up"
            elif self.previous >= 0 > diff:
                cross = "down"
        self.previous = diff
        return VWAP(source, value, 100*diff/value, value-radius, value+radius,
                    cross, cross == "up" and bar.low <= value)


@dataclass(frozen=True, slots=True)
class Frame:
    hour: Candle | None
    four: Candle | None
    trend: int
    structure: Levels
    daily: VWAP
    weekly: VWAP


def _aggregate(bars):
    return Candle(bars[0].timestamp, bars[0].open, max(b.high for b in bars),
                  min(b.low for b in bars), bars[-1].close, sum(b.volume for b in bars),
                  sum(b.quote_asset_volume for b in bars) if bars[0].quote_asset_volume is not None else None)


def frames(market: MarketData, width=2, bands=1):
    step = market.interval
    if step not in (timedelta(minutes=5), timedelta(minutes=15)) or not market.candles:
        raise ValueError("se requiere una base de 5m o 15m")
    start = market.candles[0].timestamp
    if start.utcoffset() != timedelta(0) or start.time() != RESEARCH_END.time():
        raise ValueError("se requiere inicio a medianoche UTC")
    if start + len(market.candles)*step > RESEARCH_END:
        raise ValueError("reserva 2025")
    hourly = timedelta(hours=1)//step
    daily, weekly = _Session(bands), _Session(bands)
    structure = Structure(width)
    levels = Levels()
    hour = four = None
    trend = 0
    for i, bar in enumerate(market.candles, 1):
        if bar.timestamp != start+(i-1)*step or bar.timestamp.utcoffset() != timedelta(0):
            raise ValueError("marco discontinuo o fuera de UTC")
        with localcontext(ACCOUNTING_CONTEXT):
            if i % hourly == 0:
                hour = _aggregate(market.candles[i-hourly:i])
                levels = structure.update(hour)
            if i % (4*hourly) == 0:
                current = _aggregate(market.candles[i-4*hourly:i])
                if four:
                    trend = int(current.close > four.close) - int(current.close < four.close)
                four = current
            day = bar.timestamp.date()
            point = Frame(hour, four, trend, levels, daily.update(day, bar),
                          weekly.update(day.isocalendar()[:2], bar))
        yield point
