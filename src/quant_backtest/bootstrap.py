"""Bootstrap de bloques móviles emparejados. Filas diarias, columnas de experimentos."""

from datetime import date

import numpy as np

from .engine import RESEARCH_END


def check_window(start: str, end: str, n: int) -> int:
    first, stop = date.fromisoformat(start), date.fromisoformat(end)
    if stop > RESEARCH_END.date() or (stop - first).days != n or n < 2:
        raise ValueError("rango no continuo o fuera del período permitido")
    return first.toordinal()


def block_starts(n, length, draws, seed):
    if not 0 < length < n or draws < 1:
        raise ValueError("bloque o número de réplicas inválido")
    rng = np.random.default_rng(seed)
    return rng.integers(n - length + 1, size=(draws, (n + length - 1) // length))


def _statistics(total, squared, difference, drop, n):
    mean = total / n
    variance = (squared - total * mean) / (n - 1)
    valid = variance > 64 * np.finfo(float).eps * squared / (n - 1)
    sharpe = np.full_like(mean, np.nan)
    np.divide(mean * np.sqrt(365), np.sqrt(np.maximum(variance, 0)), out=sharpe, where=valid)
    return {"mean": mean, "sharpe": sharpe, "drawdown": -np.expm1(-drop), "excess": difference / n}


def _features(data, delta, length):
    # Por bloque guardamos el peor descenso interno y los extremos para
    # computar también descensos desde máximos de bloques anteriores.
    def windows(x):
        return np.lib.stride_tricks.sliding_window_view(x, length, axis=0)
    values = windows(data)
    path = np.cumsum(windows(np.log1p(data)), axis=-1)
    peak = np.maximum.accumulate(np.maximum(path, 0), axis=-1)
    return (values.sum(-1), windows(data ** 2).sum(-1), windows(delta).sum(-1),
            path[..., -1], peak[..., -1], path.min(-1), (peak - path).max(-1))


def observed(data, control):
    total, squared, diff, _, _, _, drop = _features(data, data - control, len(data))
    return _statistics(total[0], squared[0], diff[0], drop[0], len(data))


def resample(data, control, starts, length):
    """Usar los mismos inicios para todas las columnas, incluido el control.

    El último bloque se trunca. El centro nulo pondera los extremos según la
    probabilidad exacta de inclusión del diseño no circular.
    """
    if (data.ndim != 2 or control.shape != data.shape or not np.isfinite(data).all()
            or not np.isfinite(control).all() or (data <= -1).any() or (control <= -1).any()):
        raise ValueError("los retornos deben ser finitos, alineados y mayores que -1")
    n, columns = data.shape
    if (not 0 < length < n or starts.ndim != 2 or starts.shape[1] != (n + length - 1) // length
            or starts.min() < 0 or starts.max() > n - length):
        raise ValueError("índices fuera de la ventana")
    total, squared, difference, wealth, peak, drop = np.zeros((6, len(starts), columns))
    delta = data - control
    features = _features(data, delta, length)
    center = np.zeros(columns)
    for j, index in enumerate(starts.T):
        remaining = n - j * length
        if remaining < length:
            features = _features(data, delta, remaining)
        sums, sums2, diffs, change, high, low, internal = features
        center += diffs[:n-length+1].mean(axis=0)
        total += sums[index]
        squared += sums2[index]
        difference += diffs[index]
        np.maximum(drop, internal[index], out=drop)
        np.maximum(drop, peak - (wealth + low[index]), out=drop)
        np.maximum(peak, wealth + high[index], out=peak)
        wealth += change[index]
    return _statistics(total, squared, difference, drop, n), center / n


def effective_size(delta, length):
    """Tamaño efectivo orientativo de la media con núcleo Bartlett."""
    n = len(delta)
    centered = delta - delta.mean(axis=0)
    ss = (centered ** 2).sum(axis=0)
    long_run = ss.copy()
    for lag in range(1, length):
        long_run += 2 * (1 - lag / length) * (centered[lag:] * centered[:-lag]).sum(axis=0)
    valid = (long_run > 0) & (np.ptp(delta, axis=0) > 0)
    estimate = np.divide(n * ss, long_run, out=np.full_like(ss, np.nan), where=valid)
    return np.clip(estimate, 1, n)


def tail_p(null, value):
    return (1 + np.count_nonzero(null >= value)) / (len(null) + 1)


def holm(p_values):
    p = np.asarray(p_values)
    order = p.argsort()
    adjusted = np.empty(len(p))
    adjusted[order] = np.minimum(1, np.maximum.accumulate(p[order] * np.arange(len(p), 0, -1)))
    return adjusted
