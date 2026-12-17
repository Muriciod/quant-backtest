"""Panel común por apertura UTC. Las etiquetas solo se crean para el tramo solicitado."""
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from quant_backtest.calibration import _ar
from quant_backtest.context import Structure
from quant_backtest.data import Candle, MarketData, load_market, parse_interval
from quant_backtest.strategies import Donchian
from quant_terminal.spot import _local
from .config import CORE, GROUPS, SCENARIOS, digest, experiment

SPOT = {
    "BTC": "2383a81efa09f88d357e497cdc82f5c2c47b952744414b146cd3d7356f94c8be",
    "ETH": "107d8f28d0fc6b2d78f25a17a889ba64b4617898c5acbb5b563a617de8bcb836",
}
WARM = 24
DELAY = 2


def spot_path(project, asset):
    if asset not in SPOT or not isinstance(project, Path) or not project.is_absolute():
        raise ValueError("Proyecto o símbolo no autorizado.")
    path = project / f"market-data/processed/{asset}USDT/1h/2022-01-01_2023-01-01/ohlcv.csv"
    try:
        info = _local(path).stat()
        if info.st_nlink != 1 or not path.is_file() or not 0 < info.st_size <= 4_000_000:
            raise ValueError("Archivo de contado no válido.")
    except OSError as exc:
        raise ValueError(f"Falta el CSV local de {asset} de 2022. Revisá Datos → Localizar carpetas.") from exc
    return path


def windows(config, fold):
    if type(fold) is not int or not 0 <= fold < 3:
        raise ValueError("Ventana exterior desconocida.")
    train, size = (140, 45) if config["source"] == "asd" else (15, 8)
    start = (train + fold * size) * 24
    return tuple((start + i * size * 24, start + (i + 1) * size * 24) for i in range(3))


def synthetic(spec):
    scenario = spec["scenario"]
    rng = np.random.default_rng([spec["seed"], SCENARIOS.index(scenario)])
    n, m = 55 * 24, len(spec["assets"])
    step = parse_interval(spec["interval"])
    start = datetime(2000, 1, 1, tzinfo=UTC)
    stamps = [start + i * step for i in range(n)]
    hours = np.array([t.hour + t.minute / 60 for t in stamps])
    shocks = (rng.standard_t(3, (n, m + 1)) / np.sqrt(3) if scenario == "tails"
              else rng.normal(size=(n, m + 1)))
    noise = shocks[:, 1:]
    if scenario != "iid":
        noise = np.sqrt(.6) * shocks[:, :1] + np.sqrt(.4) * noise
    changes = 35 * np.clip(noise, -5, 5)
    if scenario == "volatility":
        changes[:n//2] *= .5
        changes[n//2:] *= 1.5
    elif scenario == "ar":
        changes = _ar(changes)
    elif scenario == "drift":
        days = np.array([(t.date() - start.date()).days for t in stamps])
        signs = np.where(rng.random(days[-1]+1) < .03, -1, 1)
        signs[0] = rng.choice([-1, 1])
        changes += 15 * np.cumprod(signs)[days, None]
    elif scenario in ("signal", "partial"):
        changes[:, :1 if scenario == "partial" else m] += 55 * np.sin(hours[:, None] * np.pi / 12)
    for j, asset in enumerate(spec["assets"]):
        prices = np.r_[100., 100 * np.cumprod(1 + changes[:, j] / 10000)]
        volume = rng.uniform(2e6, 6e6, size=n) / prices[1:]
        rows = [(str(a), str(max(a, b)*1.001), str(min(a, b)*.999), str(b), str(v))
                for a, b, v in zip(prices[:-1], prices[1:], volume, strict=True)]
        bars = tuple(Candle(t, *map(Decimal, row)) for t, row in zip(stamps, rows, strict=True))
        yield MarketData(asset+"USDT", step, bars, digest([asset, spec["interval"], rows]))


def keys(config):
    return list(dict.fromkeys(k for group in config["features"] for k in GROUPS[group]))


def features(config, markets):
    columns = keys(config)
    arrays = []
    for market in markets:
        bars = market.candles
        close = np.array([float(b.close) for b in bars])
        returns = 10000 * np.log(close[1:] / close[:-1])
        channel = Donchian(12, 12)
        bounds = [channel.observe(b) for b in bars][WARM:]
        if any(high == low for high, low in bounds):
            raise ValueError("Rango histórico nulo. No se imputan variables.")
        fields = dict(log1=returns[WARM-1:], log6=10000*np.log(close[WARM:]/close[WARM-6:-6]),
                      range12=[float((b.close-lo)/(hi-lo)) for b, (hi, lo) in zip(bars[WARM:], bounds, strict=True)],
                      rms24=np.sqrt(sliding_window_view(returns**2, WARM).mean(axis=1)))
        if "activity" in config["features"]:
            volumes = np.array([float(b.volume) for b in bars])
            prior = sliding_window_view(volumes[:-1], WARM).mean(axis=1)
            if (prior <= 0).any():
                raise ValueError("Volumen histórico insuficiente.")
            hour = np.array([(b.timestamp + market.interval).hour for b in bars[WARM:]])
            fields.update(volume24=volumes[WARM:]/prior, sin=np.sin(hour*np.pi/12), cos=np.cos(hour*np.pi/12))
        if "structure" in config["features"]:
            structure = Structure(interval=market.interval)
            tr = np.array([float(max(b.high, a.close)-min(b.low, a.close)) for a, b in zip(bars, bars[1:])])
            fields.update(body=[float(b.close/b.open - 1)*10000 for b in bars[WARM:]],
                          atr14=10000*sliding_window_view(tr, 14).mean(axis=1)[WARM-14:]/close[WARM:],
                          trend=[structure.update(b).direction for b in bars][WARM:])
        arrays.append(np.column_stack([fields[k] for k in columns if k in fields]))
    x = np.stack(arrays, axis=1)
    if "relative" in config["features"]:
        r = x[:, :, CORE.index("log6")]
        relative = r - r.mean(axis=1, keepdims=True)
        dispersion = np.broadcast_to(r.std(axis=1, keepdims=True), r.shape)
        x = np.dstack((x, relative, dispersion))
    if not np.isfinite(x).all():
        raise ValueError("Variables incompletas.")
    return np.pad(x, ((WARM, 0), (0, 0), (0, 0)), constant_values=np.nan)


def audit_prefix(config, markets, x, stop):
    partial = tuple(MarketData(m.symbol, m.interval, m.candles[:stop], "") for m in markets)
    if not np.array_equal(features(config, partial), x[:stop], equal_nan=True):
        raise ValueError("Una variable depende del futuro.")


@dataclass(frozen=True, eq=False)
class Panel:
    config: dict
    markets: tuple[MarketData, ...]
    x: np.ndarray
    clock: list

    @property
    def hashes(self):
        return {m.symbol: m.sha256 for m in self.markets}


def assemble(spec, markets):
    historical = spec["source"] == "asd"
    start = datetime(2022 if historical else 2000, 1, 1, tzinfo=UTC)
    step = parse_interval(spec["interval"])
    n = windows(spec, 2)[-1][1]
    for asset, m in zip(spec["assets"], markets, strict=True):
        if (m.symbol != asset+"USDT" or m.interval != step or len(m.candles) != n
                or historical and m.sha256 != SPOT[asset]
                or any(b.timestamp.tzinfo != UTC or b.timestamp != start + i*step
                       for i, b in enumerate(m.candles))):
            raise ValueError("Calendario, origen o integridad del panel no autorizado.")
    x = features(spec, markets)
    audit_prefix(spec, markets, x, windows(spec, 0)[0][0])
    x.flags.writeable = False
    seconds = int(step.total_seconds())
    first = int(start.timestamp())
    span = DELAY + spec["horizon"]
    clock = [[first + (i+k)*seconds for k in (1, DELAY, span)] for i in range(WARM, n-span)]
    return Panel(spec, markets, x, clock)


def prepare(config, project):
    spec = experiment(config)
    if spec["source"] == "asd":
        markets = tuple(load_market(spot_path(project, a), a+"USDT", "1h", expected_sha256=SPOT[a])
                        for a in spec["assets"])
    else:
        markets = tuple(synthetic(spec))
    return assemble(spec, markets)


def labels(panel, start, stop):
    """Aperturas solo dentro de [start, stop). La última etiqueta acaba antes de stop."""
    h = panel.config["horizon"]
    if not WARM <= start < stop-DELAY-h or stop > len(panel.markets[0].candles):
        raise ValueError("Corte insuficiente para purgar las etiquetas.")
    prices = np.array([[float(b.open) for b in m.candles[start+DELAY:stop]] for m in panel.markets]).T
    if panel.config["target"] == "up":
        return (prices[h:] > prices[:-h]).astype(int)
    forward = 10000 * (prices[h:] / prices[:-h] - 1)
    return forward if panel.config["target"] == "return" else (forward > 32.05).astype(int)
