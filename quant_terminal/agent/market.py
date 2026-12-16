"""Minutos sintéticos UTC y contexto descriptivo. Ningún lector de archivos de mercado."""
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal as D, localcontext
from math import isclose, isfinite, sqrt
from random import Random
from types import MappingProxyType

from quant_backtest.context import Structure, _Session as SessionVWAP
from quant_backtest.data import Candle
from quant_backtest.engine import RESEARCH_END
from quant_backtest.execution import ACCOUNTING_CONTEXT, BPS, ZERO
from quant_backtest.strategies import Donchian

MINUTE = timedelta(minutes=1)
START = datetime(2000, 1, 1, tzinfo=UTC)
PUBLIC_START_US = int(datetime(2026, 1, 1, tzinfo=UTC).timestamp()) * 1_000_000
PRICES = dict(BTC=60000, ETH=3000, NEAR=5, AVAX=35, LINK=15)
ASSETS = tuple(PRICES)
SCENARIOS = ("bull", "bear", "range", "volatile", "mixed", "quiet")
WIDTHS = {"1m": 1, "5m": 5, "15m": 15, "1h": 60, "4h": 240, "1d": 1440}
UNITS = dict(price="USDT", change="pb", volume="base", volatility="pb", spread="pb",
             liquidity="USDT", trend="estado", upper="USDT", lower="USDT", ema="USDT",
             vwap="USDT", atr="USDT", relative="×", momentum="pb", displacement="USDT",
             pivot_high="USDT", pivot_low="USDT", structure="estado", breakout="estado",
             buy="base", sell="base", delta="base", cvd="base", pressure="ratio", poc="USDT",
             bid="USDT", ask="USDT", bid_depth="base", ask_depth="base", obi="ratio",
             bid_peak="USDT", ask_peak="USDT", oi="base", mark="USDT", funding="tasa")
FUNDING = D("0.0001")


def ms(t):
    return int(t.timestamp()*1000)


def number(x):
    return float(x) if isinstance(x, D) else x


def observation(key, value, source, time, available, quality="ok"):
    valid = value is not None and quality == "ok"
    return dict(value=number(value) if valid else None, unit=UNITS[key], source=source,
                time=time, available=available, valid=valid,
                quality="missing" if not valid and quality == "ok" else quality)


@dataclass(frozen=True, slots=True)
class Opening:
    asset: str
    time: datetime
    price: D
    spread: D
    liquidity: D
    source: str = "synthetic"


@dataclass(frozen=True, slots=True)
class Quote:
    asset: str
    bar: Candle
    spread: D
    liquidity: D
    available: datetime
    source: str = "synthetic"


class SyntheticPath:
    """Innovaciones en pb. La corriente aleatoria se separa por uso, semilla y activo."""
    def __init__(self, key, scenario, price):
        self.rng = Random(key)
        self.scenario = scenario
        self.initial = self.price = D(price)
        self.previous = 0.0
        self.index = 0

    def advance(self):
        case = self.scenario
        if case == "mixed":
            case = SCENARIOS[(self.index // 90) % 4]
        self.index += 1
        distance = float(self.price/self.initial-1)
        drift = {"bull": 3, "bear": -3, "range": -max(-6, min(6, distance*600)),
                 "volatile": 0, "quiet": 0}[case]
        shock = self.rng.gauss(0, 21 if case == "volatile" else 8)
        change = drift + .27*self.previous + shock
        if abs(distance) > .15:
            change -= distance*40
        self.previous = 0 if case == "quiet" else max(-100, min(change, 100))
        self.price = (self.price*(1+D(str(round(self.previous, 5)))/BPS)).quantize(D(".00000001"))
        return self.price


class MarketDataProvider:
    def __init__(self, seed=26, scenario="mixed", spread=D(2)):
        if (scenario not in SCENARIOS or type(seed) is not int or not 0 <= seed < 2**31
                or not isinstance(spread, D) or not spread.is_finite() or not 0 <= spread <= 100):
            raise ValueError("Escenario, semilla o spread inválido.")
        self.paths = {a: SyntheticPath(f"demo/{seed}/{a}", scenario, p) for a, p in PRICES.items()}
        self.rng = Random(f"depth/{seed}")
        self.spread, self.time = spread, START
        self._open = None

    def openings(self):
        if self._open is None:
            self._open = {a: Opening(a, self.time, path.price, self.spread,
                                     D(self.rng.randrange(3000, 9001)))
                          for a, path in self.paths.items()}
        return self._open.copy()

    def next(self):
        batch = {}
        with localcontext(ACCOUNTING_CONTEXT):
            for a, op in self.openings().items():
                close = self.paths[a].advance()
                wick = self.rng.randrange(1, 10) * op.price/BPS
                high = max(op.price, close) + wick
                low = min(op.price, close) - wick
                volume = (D(self.rng.randrange(20000, 150000))/op.price).quantize(D(".000001"))
                bar = Candle(op.time, op.price, high, low, close, volume)
                batch[a] = Quote(a, bar, op.spread, op.liquidity, op.time + MINUTE)
        self._open = None
        self.time += MINUTE
        return batch


def valid_decimal(x):
    return isinstance(x, D) and x.is_finite()


def validate_opening(op, at):
    if (not isinstance(op, Opening) or op.source != "synthetic" or op.asset not in ASSETS
            or op.time != at or op.time.utcoffset() != timedelta(0)
            or at < START or at + MINUTE >= RESEARCH_END or at.second or at.microsecond
            or not all(valid_decimal(x) for x in (op.price, op.spread, op.liquidity))
            or op.price <= 0 or op.liquidity < 0 or not 0 <= op.spread <= 100):
        raise ValueError("Apertura inválida, atrasada o reservada.")


def validate_quote(q, at):
    if not isinstance(q, Quote) or not isinstance(q.bar, Candle):
        raise ValueError("Falta una vela.")
    b = q.bar
    validate_opening(Opening(q.asset, b.timestamp, b.open, q.spread, q.liquidity, q.source), at-MINUTE)
    if (q.available != at or q.available.utcoffset() != timedelta(0)
            or not all(valid_decimal(x) for x in (b.high, b.low, b.close, b.volume))
            or not 0 < b.low <= min(b.open, b.close) <= max(b.open, b.close) <= b.high
            or b.volume < 0):
        raise ValueError("Datos incompletos, desincronizados o aún no disponibles.")


@dataclass(frozen=True, slots=True)
class MarketContext:
    asset: str
    at: datetime
    values: dict
    frames: dict
    source: str = "synthetic"
    quality: str = "ok"

    def describe(self):
        stamp = ms(self.at)
        return {k: observation(k, v, self.source, stamp, stamp, self.quality)
                for k, v in self.values.items()}

    def snapshot(self):
        return dict(asset=self.asset, time=ms(self.at), source=self.source, quality=self.quality,
                    values={k: number(v) for k, v in self.values.items()}, frames=self.frames)


class Frame:
    def __init__(self, width):
        self.width = width
        self.count = 0
        self.confirmed = None
        self.history = deque(maxlen=300)

    def update(self, bar, ema, vwap):
        if not self.count:
            self.open = bar.open
            self.high, self.low, self.volume = bar.high, bar.low, ZERO
        self.high, self.low = max(self.high, bar.high), min(self.low, bar.low)
        self.volume += bar.volume
        self.count += 1
        if self.count == self.width:
            end = ms(bar.timestamp + MINUTE)
            point = dict(t=end-60000*self.width, o=float(self.open), h=float(self.high),
                         l=float(self.low), c=float(bar.close), v=float(self.volume))
            if self.width == 1:
                point.update(ema=number(ema), vwap=number(vwap))
            self.confirmed = point
            self.history.append(point)
            self.count = 0
        return dict(confirmed=self.confirmed, pending=self.count)


class FeatureEngine:
    def __init__(self):
        self.structure = Structure(interval=MINUTE)
        self.channel = Donchian(20, 20)
        self.vwap = SessionVWAP(1)
        self.frames = {key: Frame(n) for key, n in WIDTHS.items()}
        self.bars, self.ranges, self.changes = deque(maxlen=20), deque(maxlen=14), deque(maxlen=20)
        self.ema = None

    def update(self, q):
        expected = self.bars[-1].timestamp + 2*MINUTE if self.bars else START + MINUTE
        validate_quote(q, expected)
        with localcontext(ACCOUNTING_CONTEXT):
            return self._apply(q)

    def _apply(self, q):
        b = q.bar
        levels = self.structure.update(b)
        upper, lower = self.channel.observe(b) or (None, None)
        vwap = self.vwap.update(b.timestamp.date(), b).value
        prev = self.bars[-1].close if self.bars else b.open
        change = (b.close/prev-1)*BPS
        self.ranges.append(max(b.high, prev)-min(b.low, prev))
        self.changes.append(float(change))
        self.ema = b.close if self.ema is None else self.ema + 2*(b.close-self.ema)/21
        ema = self.ema if len(self.bars) >= 19 else None
        atr = sum(self.ranges)/14 if len(self.ranges) == 14 else None
        momentum = (b.close/self.bars[-3].close-1)*BPS if len(self.bars) >= 3 else None
        volume = sum(r.volume for r in self.bars) if len(self.bars) == 20 else None
        vol = None
        if len(self.changes) == 20:
            mean = sum(self.changes)/20
            vol = sqrt(sum((x-mean)**2 for x in self.changes)/20)
        self.bars.append(b)
        frames = {key: f.update(b, ema, vwap) for key, f in self.frames.items()}
        values = dict.fromkeys(UNITS)
        values.update(price=b.close, change=change, volume=b.volume, volatility=vol, spread=q.spread,
                      liquidity=q.liquidity, upper=upper, lower=lower, ema=ema, vwap=vwap, atr=atr,
                      relative=b.volume*20/volume if volume else None, momentum=momentum,
                      displacement=b.close-b.open, pivot_high=levels.high, pivot_low=levels.low,
                      structure=levels.high_kind or levels.low_kind, breakout=levels.event,
                      trend={0: "Lateral", 1: "Alcista", -1: "Bajista"}[levels.direction],
                      mark=b.close, funding=FUNDING)
        return MarketContext(q.asset, q.available, MappingProxyType(values), frames)


class MarketScanner:
    def __init__(self):
        self.engines = {s: FeatureEngine() for s in ASSETS}
        self.at = START
        self.contexts = {}

    def update(self, batch, at):
        if set(batch) != set(ASSETS) or at != self.at + MINUTE:
            raise ValueError("Falta un activo o hay una discontinuidad temporal.")
        for symbol, q in batch.items():
            validate_quote(q, at)
            if symbol != q.asset:
                raise ValueError("El activo no corresponde a la fuente.")
        with localcontext(ACCOUNTING_CONTEXT):
            self.contexts = {s: self.engines[s]._apply(batch[s]) for s in ASSETS}
        self.at = at
        return self.contexts

    def bars(self, asset, interval="1m", through=None):
        rows = list(self.engines[asset].frames[interval].history)
        if through is not None:
            return [b for b in rows if b["t"]+WIDTHS[interval]*60000 <= through]
        return rows


def _finite(value):
    try:
        if isinstance(value, bool):
            return None
        n = float(value)
        return n if isfinite(n) else None
    except (TypeError, ValueError, OverflowError):
        return None


def _covered(item):
    """No alcanza con la bandera de sincronía para acreditar profundidad a 10 pb."""
    depth = item.get("depth")
    if not item.get("bilateral") or not isinstance(depth, (list, tuple)) or len(depth) < 2:
        return False
    pair = depth[1]
    obi, spread = _finite(item.get("obi")), _finite(item.get("spread"))
    return (isinstance(pair, (list, tuple)) and len(pair) == 2
            and all((_finite(n) or 0) > 0 for n in pair)
            and obi is not None and -1 <= obi <= 1 and spread is not None and spread > 0)


def _flow(item):
    buy, sell = _finite(item.get("buy")), _finite(item.get("sell"))
    prints = item.get("prints") or []
    try:
        if (buy is None or sell is None or min(buy, sell) < 0
                or any(not all(isfinite(x) for x in (p, b, s)) or p <= 0 or min(b, s) < 0 or not b+s
                       for p, b, s in prints)
                or not isclose(sum(row[1] for row in prints), buy)
                or not isclose(sum(row[2] for row in prints), sell)):
            return None, None, []
    except (TypeError, ValueError, IndexError, OverflowError):
        return None, None, []
    return buy, sell, prints


def observe(status):
    """Un corte del monitor, sin velas inventadas ni interfaz de ejecución."""
    rows = {}
    assets = {row["symbol"]: row for row in status["assets"]}
    updated = status.get("updated_us") or 0
    checked = status.get("checked_us", updated)
    for s in ASSETS:
        item = assets.get(s+"USDT", {})
        cut = item.get("cut") or 0
        bid, ask = _finite(item.get("bid")), _finite(item.get("ask"))
        if s not in ("BTC", "ETH"):
            quality = "unsupported"
        elif status["state"] != "running":
            quality = "offline"
        elif status["stale"] or not 0 <= updated-cut <= 1_000_000:
            quality = "stale"
        elif not status["clock_ok"] or min(cut, updated) < PUBLIC_START_US:
            quality = "clock"
        elif not PUBLIC_START_US <= (item.get("exchange_us") or 0) <= (item.get("local_us") or 0) <= cut:
            quality = "desync"
        elif not 0 <= checked-item["exchange_us"] <= 2_000_000:
            quality = "stale"
        elif not item.get("synced") or bid is None or ask is None or not 0 < bid < ask:
            quality = "desync"
        elif not _covered(item):
            quality = "incomplete"
        else:
            quality = "ok"
        features = {}
        valid = quality == "ok"
        at = updated//1000 if updated else None

        def add(key, value, origin, timestamp):
            if not timestamp or not PUBLIC_START_US <= timestamp <= updated:
                value, timestamp = None, None
            features[key] = observation(key, value, "USDⓈ-M · "+origin,
                                        timestamp//1000 if timestamp else None, at, quality)

        book_time = item.get("exchange_us") or item.get("local_us")
        add("price", (bid+ask)/2 if valid else None, "L2 · medio", book_time)
        for key in ("bid", "ask", "spread", "obi"):
            add(key, _finite(item.get(key)), "L2", book_time)
        for i, side in enumerate(("bid", "ask")):
            depth = item["depth"][1][i] if valid else None
            peak = (item.get("peaks") or [None, None])[i]
            add(side+"_depth", _finite(depth), "L2 · 10 pb", book_time)
            add(side+"_peak", _finite(peak[0]) if peak else None, "L2 · 10 pb", book_time)
        buys, sells, prints = _flow(item) if valid else (None, None, [])
        volume = buys+sells if None not in (buys, sells) else None
        delta = buys-sells if volume is not None else None
        poc = max(prints, key=lambda p: (p[1]+p[2], -p[0]))[0] if prints else None
        cvd = item.get("cvd") if volume is not None else None
        for key, value in dict(buy=buys, sell=sells, volume=volume, delta=delta, cvd=cvd,
                               pressure=delta/volume if volume else None, poc=poc).items():
            add(key, _finite(value), "aggTrade · 1 s", cut)
        oi_time = item.get("latest", {}).get("openInterest")
        oi = _finite(item.get("oi"))
        add("oi", oi if oi_time and checked-90_000_000 <= oi_time <= cut and oi and oi > 0 else None,
            "OI · recepción", oi_time)
        for key, field in (("mark", "mark"), ("funding", "rate")):
            t = item.get("mark_us")
            stamp = item.get("mark_exchange_us") or t
            value = _finite(item.get(field))
            if (not t or not checked-2_000_000 <= stamp <= t <= updated
                    or (key == "mark" and (value or 0) <= 0)):
                value = None
            source = "markPrice · indicativo" if item.get("mark_exchange_us") else "markPrice · recepción"
            add(key, value, source, stamp)
        rows[s] = dict(quality=quality, features=features, time=cut//1000 if cut else None,
                       prints=prints[:80], levels=len(prints))
    return rows
