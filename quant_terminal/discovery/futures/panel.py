"""Datos alineados por apertura. No hay generación de etiquetas en la comprobación de fuentes."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from quant_backtest.data import Candle, MarketData
from ..config import digest
from ..data import WARM
from .contract import HOUR, RECIPE, SCENARIOS, experiment, start_date, windows


@dataclass(frozen=True, slots=True)
class Payment:
    at: datetime
    rate: Decimal
    mark: Decimal | None


@dataclass(frozen=True, eq=False)
class FuturesPanel:
    config: dict
    markets: tuple
    marks: tuple
    funding: tuple
    x: np.ndarray
    clock: list

    @property
    def hashes(self):
        return {m.symbol: m.sha256 for m in self.markets}


def synthetic(config):
    if config["source"] != "perpetual":
        raise ValueError("Se requieren futuros ficticios.")
    scenario = config["scenario"]
    rules = RECIPE["calibration"]
    rng = np.random.default_rng([config["seed"], SCENARIOS.index(scenario)])
    start = start_date("synthetic")
    n, m = windows("synthetic", 2)[-1][1], len(config["assets"])
    wave = np.sin((np.arange(n) % 24)*np.pi/12)
    shocks = (rng.standard_t(3, (n, m+1))/np.sqrt(3) if scenario == "tails" else rng.normal(size=(n, m+1)))
    noise = shocks[:, 1:]
    if scenario != "iid":
        v = rules["common_variance"]
        noise = np.sqrt(v)*shocks[:, :1] + np.sqrt(1-v)*noise
    moves = rules["noise_bp"]*np.clip(noise, -5, 5)
    if scenario == "volatility":
        moves[:n//2] *= .5
        moves[n//2:] *= 1.5
    if scenario in ("positive", "negative", "friction", "partial"):
        strength = rules["weak_bp"] if scenario == "friction" else rules["signal_bp"]
        sign = -1 if scenario == "negative" else 1
        moves[:, :1 if scenario == "partial" else m] += sign*strength*wave[:, None]
    for j, asset in enumerate(config["assets"]):
        close = 100*np.cumprod(1 + moves[:, j]/10000)
        quotes = rng.uniform(3e6, 7e6, size=n)
        mark = close/(1+5*wave/10000)
        candles, marks, payments = [], [], {}
        identity = digest([asset, close.tolist(), mark.tolist(), quotes.tolist(), "alternating-1bp"])
        for i in range(n):
            t = start + i*HOUR
            a, b = (close[i-1] if i else 100.), close[i]
            ma, mb = (mark[i-1] if i else 100.), mark[i]
            candles.append(Candle(t, *map(Decimal, map(str, (a, max(a,b)*1.001, min(a,b)*.999, b,
                                                           quotes[i]/b, quotes[i])))))
            marks.append(Candle(t, *map(Decimal, map(str, (ma, max(ma,mb)*1.001, min(ma,mb)*.999, mb, 0)))))
            if i % 8 == 0:
                rate = Decimal("-.0001") if i % 16 else Decimal(".0001")
                payments[i] = Payment(t, rate, marks[-1].open)
        yield MarketData(asset+"USDT", HOUR, tuple(candles), identity), tuple(marks), payments


def validate(market, marks, payments, start, n):
    if (market.interval != HOUR or len(market.candles) != n or len(marks) != n
            or sorted(payments) != list(range(0, n, 8))):
        raise ValueError("Calendario o financiación incompletos.")
    for i, (b, mark) in enumerate(zip(market.candles, marks, strict=True)):
        t = start+i*HOUR
        for bar in (b, mark):
            if (bar.timestamp != t or bar.timestamp.utcoffset() != timedelta(0)
                    or not all(p.is_finite() and p > 0 for p in (bar.low, bar.high, bar.open, bar.close))
                    or bar.low > min(bar.open, bar.close) or bar.high < max(bar.open, bar.close)):
                raise ValueError("Hora UTC o precios OHLC no válidos.")
        if (not b.volume.is_finite() or b.volume <= 0 or b.quote_asset_volume is None
                or not b.quote_asset_volume.is_finite() or b.quote_asset_volume <= 0):
            raise ValueError("Falta volumen negociado.")
        if i in payments:
            p = payments[i]
            if (p.at.utcoffset() != timedelta(0) or not 0 <= (p.at-t).total_seconds()*1000 < RECIPE["payment_skew_ms"]
                    or not p.rate.is_finite() or abs(p.rate) >= 1
                    or p.mark is not None and (not p.mark.is_finite() or p.mark <= 0)):
                raise ValueError("Instante, tasa o marca de financiación inválidos.")


def features(markets, marks):
    result = []
    for market, candles in zip(markets, marks, strict=True):
        bars = market.candles
        c = np.array([float(b.close) for b in bars])
        q = np.array([float(b.quote_asset_volume) for b in bars])
        m = np.array([float(b.close) for b in candles])
        r = 10000*np.log(c[1:]/c[:-1])
        size = np.array([float(b.high-b.low) for b in bars])
        result.append(np.column_stack((
            r[WARM-1:], 10000*np.log(c[WARM:]/c[WARM-6:-6]), abs(r[WARM-1:]),
            10000*size[WARM:]/c[WARM:], np.sqrt(sliding_window_view(r*r, WARM).mean(axis=1)),
            q[WARM:]/sliding_window_view(q[:-1], WARM).mean(axis=1), 10000*(c[WARM:]/m[WARM:]-1))))
    x = np.stack(result, axis=1)
    if not np.isfinite(x).all():
        raise ValueError("Observables incompletos.")
    return np.pad(x, ((WARM, 0), (0, 0), (0, 0)), constant_values=np.nan)


def assemble(config, series):
    spec = experiment(config)
    symbols = [a+"USDT" for a in spec["assets"]]
    rows = list(series)
    by_symbol = {row[0].symbol: row for row in rows}
    if len(rows) != len(symbols) or set(by_symbol) != set(symbols):
        raise ValueError("Universo incompleto o repetido.")
    design = spec["design"]
    first, n = start_date(design), windows(design, 2)[-1][1]
    for row in rows:
        validate(*row, first, n)
    markets, marks, funding = zip(*(by_symbol[symbol] for symbol in symbols))
    x = features(markets, marks)
    end = windows(design, 0)[0][0]
    prefix = tuple(MarketData(m.symbol, HOUR, m.candles[:end], "") for m in markets)
    if not np.array_equal(features(prefix, [s[:end] for s in marks]), x[:end], equal_nan=True):
        raise ValueError("Los observables de futuros dependen del futuro.")
    x.flags.writeable = False
    epoch = int(first.timestamp())
    clock = [[epoch+(i+k)*3600 for k in (1, 2, 6)] for i in range(WARM, n-6)]
    return FuturesPanel(spec, markets, marks, funding, x, clock)


def prepare(config, project):
    spec = experiment(config)
    if spec["source"] == "perpetual":
        return assemble(spec, synthetic(spec))
    from .contract import HISTORY
    from .sources import MISSING, data_root, history
    try:
        return assemble(spec, history(data_root(), HISTORY))
    except (OSError, ValueError) as exc:
        raise ValueError(MISSING) from exc
