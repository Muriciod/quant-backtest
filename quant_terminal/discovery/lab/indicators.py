"""Variables de una sola serie continua. Los índices siempre denotan aperturas UTC."""
from decimal import Decimal
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd

from ..multi.features import _ema, _structure

SCHEMA = json.loads(Path(__file__).with_name("strategy.schema.json").read_text(encoding="utf8"))
REFERENCE = re.compile(SCHEMA["$defs"]["ref"]["pattern"])
PERIODS = dict(ema=20, sma=20, rsi=14, roc=6, slope=20, adx=14, atr=14, std=20,
               upper=20, lower=20, width=20, vol_pct=50, vwap_z=20, relative=20,
               count_relative=20, donchian_high=20, donchian_low=20, failed_low=4, failed_high=4)
UNITS = {
    name: unit for unit, group in {
        "price": "open high low close ema sma upper lower vwap_day vwap_week vwap_anchor "
                 "support resistance donchian_high donchian_low opening_high opening_low",
        "distance": "macd histogram atr std",
        "percent": "rsi adx vol_pct",
        "ratio": "roc slope width flow relative count_relative leg4",
        "atr": "support_gap resistance_gap",
        "sigma": "vwap_z shock residual basket_residual market_move btc_move",
        "base": "volume buy delta cvd obv",
        "quote": "quote",
        "count": "count",
        "flag": "hh hl lh ll equal_high equal_low premium discount",
        "event": "bos choch sweep fvg fvg_retest block block_retest failed_low failed_high",
    }.items() for name in group.split()
}
OHLC = ("open", "high", "low", "close")
FACTORS = ("residual", "basket_residual", "market_move", "btc_move")
SUMS = ("volume", "quote", "buy", "count")
FIELDS = OHLC + SUMS + tuple("mark_" + key for key in OHLC)
STEPS = tuple(SCHEMA["properties"]["step"]["enum"])


def reference(ref, step, context):
    if type(ref) is not str or len(ref) > 40 or not REFERENCE.fullmatch(ref):
        raise ValueError("Indicador o período no autorizado.")
    body, _, minutes = ref.partition("@")
    name, _, period = body.partition(":")
    native = int(minutes) if minutes else step
    if minutes and (native <= step or native not in context):
        raise ValueError("La temporalidad superior debe figurar en el contexto.")
    if name in FACTORS and minutes:
        raise ValueError("El factor contemporáneo usa el reloj de entrada.")
    if name.startswith("opening_") and native > 15:
        raise ValueError("El rango inicial requiere velas de hasta 15 minutos.")
    return name, int(period or 0), native


def _check_frame(frame, step):
    if (not isinstance(frame, pd.DataFrame) or frame.empty or not frame.columns.is_unique
            or not set(FIELDS) <= set(frame.columns)):
        raise ValueError("El tramo necesita velas completas, marcas, agresión y recuentos.")
    idx = frame.index
    if (type(step) is not int or step not in STEPS or not isinstance(idx, pd.DatetimeIndex)
            or str(idx.tz) != "UTC" or not idx.is_monotonic_increasing or not idx.is_unique
            or idx.hasnans or idx[-1].year >= 2025 or not idx.equals(idx.floor(f"{step}min"))):
        raise ValueError("Reloj fuera de la cuadrícula UTC autorizada.")
    for key in FIELDS:
        field = frame[key]
        if field.dtype.kind not in "fiu" or not np.isfinite(field.to_numpy(dtype=float, na_value=np.nan)).all():
            raise ValueError(f"Valores ausentes o no finitos en {key}.")
    data = frame.loc[:, list(FIELDS)].astype(float)
    for prefix in ("", "mark_"):
        o, h, low, c = (data[prefix + k] for k in OHLC)
        if ((low <= 0) | (low > np.minimum(o, c)) | (h < np.maximum(o, c))).any():
            raise ValueError("Precios o marcas incompatibles con su rango.")
    v, q, buy, count = (data[k] for k in SUMS)
    if ((v < 0) | (q < data.low * v - .01) | (q > data.high * v + .01)
            | (q < 0) | (buy < 0) | (buy > v) | (count < 0) | (count % 1 != 0)
            | ((v > 0) != (count > 0)) | ((v > 0) != (q > 0))).any():
        raise ValueError("Volúmenes o recuentos incompatibles.")
    return data


def aggregate(frame, source, step):
    """Agrega operaciones y marcas sin completar artificialmente un inicio, hueco o final."""
    frame = _check_frame(frame, source)
    if type(step) is not int or step not in STEPS or step % source:
        raise ValueError("Agregación fuera de la cuadrícula UTC autorizada.")
    if source == step:
        return frame
    operations = dict.fromkeys(SUMS, "sum")
    for prefix in ("", "mark_"):
        operations.update({prefix + k: op for k, op in zip(OHLC, ("first", "max", "min", "last"))})
    groups = frame.resample(f"{step}min", closed="left", label="left")
    return groups.agg(operations).loc[groups.size() == step // source]


def _divide(num, den):
    return num / den.where(den != 0)


def _standardized(y, factor=None):
    """Residuo actual respecto de 60 observaciones estrictamente anteriores."""
    prior = y.shift().rolling(60)
    surprise = y-prior.mean()
    variance = prior.var(ddof=0)
    if factor is not None:
        x = factor.shift().rolling(60)
        covariance = x.cov(y.shift(), ddof=0)
        beta = _divide(covariance, x.var(ddof=0))
        surprise -= beta*(factor-x.mean())
        variance -= covariance*beta
    return surprise / np.sqrt(variance.where(variance > 1e-18))


def _structure_series(frame, atr):
    # ASD-05 publica cada pivote dos velas después y consume la primera visita a una zona.
    values = {"atr": atr.to_numpy()[:, None]}
    _structure(values, *(frame[k].to_numpy()[:, None] for k in OHLC))
    s = {k: pd.Series(a[:, 0], index=frame.index) for k, a in values.items()}
    top, base = s["swing_high"], s["swing_low"]
    mid = (top + base) / 2
    known = (top.notna() & base.notna()).shift(fill_value=False)
    for key in ("bos", "sweep", "block", "block_retest"):
        s[key] = s[key].where(known | s[key].ne(0))
    s["choch"] = s["choch"].where(s["bos"].fillna(0).ne(0).cummax().shift(fill_value=False))
    s["block"] = s["block"].where(atr.notna())
    s["block_retest"] = s["block_retest"].where(atr.shift().notna())
    s["fvg"] = s["fvg"].where(frame.close.shift(2).notna())
    s["fvg_retest"] = s["fvg_retest"].where(frame.close.shift(3).notna())
    s.update(support=base, resistance=top,
             support_gap=_divide(abs(frame.low - base), atr),
             resistance_gap=_divide(abs(frame.high - top), atr),
             premium=(frame.close > mid).where(top > base),
             discount=(frame.close < mid).where(top > base))
    for level, high, low, equal, name in ((top, "hh", "lh", "equal_high", "swing_high_equal"),
                                           (base, "hl", "ll", "equal_low", "swing_low_equal")):
        change = level.diff()
        # Dos pivotes idénticos no producen cambio de precio, pero sí la marca de igualdad.
        pair = (change.fillna(0).ne(0) | s[name]).cummax()
        s[high] = (change > 0).where(pair)
        s[low] = (change < 0).where(pair)
        s[equal] = s[name].where(pair)
    return {k: v.astype(float) for k, v in s.items() if k in UNITS and k != "atr"}


def _failed_breakout(close, pivot, bos, sign, bars):
    """Un quiebre conserva su pivote hasta la primera recuperación o el vencimiento."""
    price = sign * close.to_numpy()
    levels = sign * pivot.to_numpy()
    event = np.zeros(len(close))
    free = 0
    for start in np.flatnonzero(bos.to_numpy() == -sign):
        if start < free:
            continue
        level = levels[start - 1]
        end = start + bars
        for i in range(start + 1, min(end + 1, len(close))):
            if price[i] > level:
                event[i] = sign
                free = i + 1
                break
        else:
            free = end + 1
            if end < len(close) and (price[start:end + 1] < level).all():
                event[end] = -sign
    return pd.Series(event, index=close.index).where(pivot.shift().notna())


def _opening(frame, step, name):
    local = frame.index.tz_convert("America/New_York")
    day = local.normalize()
    minute = local.hour * 60 + local.minute
    active = (minute >= 570) & (minute < 600)
    values = frame[name.removeprefix("opening_")].where(active)
    grouped = values.groupby(day)
    level = grouped.cummax() if name == "opening_high" else grouped.cummin()
    complete = (minute == 600 - step) & (values.notna().groupby(day).cumsum() == 30 // step)
    return level.where(complete).groupby(day).ffill()


def _adx(frame, n, tr):
    def smooth(s):
        return s.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()

    up, down = frame.high.diff(), -frame.low.diff()
    scale = smooth(tr)
    pos = _divide(smooth(up.where((up > down) & (up > 0), 0)), scale)
    neg = _divide(smooth(down.where((down > up) & (down > 0), 0)), scale)
    return 100 * smooth(_divide(abs(pos - neg), pos + neg).mask(pos + neg == 0, 0))


class Panel:
    """Caché por segmento y activo. Compartible entre reglas, nunca entre tramos."""

    def __init__(self, frame, step, *, factors=None):
        self.step = step
        self.factors = factors
        self.frames = {step: _check_frame(frame, step)}
        self.index = frame.index
        if not ((self.index[1:] - self.index[:-1]) == pd.Timedelta(minutes=step)).all():
            raise ValueError("Separá los tramos antes de calcular indicadores.")
        self._series = {}
        self._aligned = {}
        self._regimes = None

    def _frame(self, native):
        if native not in self.frames:
            self.frames[native] = aggregate(self.frames[self.step], self.step, native)
        return self.frames[native]

    def get(self, ref):
        if ref not in self._aligned:
            name, period, native = reference(ref, self.step, STEPS)
            series = self._native(name, period, native)
            if native > self.step:
                # Una vela superior que abre a t se conoce al cierre de la inferior t+N-n.
                ready = series.index + pd.Timedelta(minutes=native - self.step)
                series = series.set_axis(ready).reindex(self.index, method="ffill")
            self._aligned[ref] = series
        return self._aligned[ref]

    def _native(self, name, n, step):
        key = (name, n, step)
        if key not in self._series:
            frame = self._frame(step)
            if frame.empty:
                self._series[key] = pd.Series(index=frame.index, dtype=float)
            elif name in OHLC + SUMS:
                self._series[key] = frame[name]
            elif name in PERIODS or name in FACTORS or name in ("leg4", "shock", "macd", "histogram", "vwap_day", "vwap_week",
                                              "vwap_anchor", "obv", "delta", "cvd", "flow",
                                              "opening_high", "opening_low"):
                self._series[key] = self._compute(name, n, step, frame)
            else:
                structure = _structure_series(frame, self._native("atr", 14, step))
                self._series.update({(k, 0, step): s for k, s in structure.items()})
        return self._series[key]

    def _compute(self, name, n, step, f):
        def get(key, period=0):
            return self._native(key, period, step)

        c, h, low = f.close, f.high, f.low
        if name == "leg4":
            return c.pct_change(4, fill_method=None).shift(3)
        if name == "shock":
            return _standardized(c.pct_change(fill_method=None))
        if name in FACTORS:
            if self.factors is None:
                return pd.Series(np.nan, index=f.index)
            asset, returns = self.factors
            if name == "residual" and asset == "BTC":
                return pd.Series(np.nan, index=f.index)
            x = (returns["BTC"] if name in ("residual", "btc_move") else
                 sum(v for k,v in returns.items() if k != asset)/(len(returns)-1))
            if name in ("btc_move", "market_move"):
                return _standardized(x)
            return _standardized(returns[asset], x)
        if name == "ema":
            return pd.Series(_ema(c.to_numpy(), n)[:, 0], index=f.index)
        if name == "sma":
            return c.rolling(n).mean()
        if name == "macd":
            return get("ema", 12) - get("ema", 26)
        if name == "histogram":
            macd = get("macd")
            return macd - macd.ewm(span=9, min_periods=9, adjust=False).mean()
        if name == "slope":
            return get("sma", n).pct_change(fill_method=None)
        if name == "roc":
            return c.pct_change(n, fill_method=None)
        if name == "rsi":
            delta = c.diff()
            total = delta.abs().rolling(n).sum()
            return 100 * _divide(delta.clip(lower=0).rolling(n).sum(), total).mask(total == 0, .5)
        if name in ("atr", "adx"):
            prev = c.shift()
            tr = np.fmax(h - low, np.maximum(abs(h - prev), abs(low - prev)))
            return tr.rolling(n).mean() if name == "atr" else _adx(f, n, tr)
        if name == "vol_pct":
            return 100 * (get("atr", 14) / c).rolling(n).rank(pct=True)
        if name == "std":
            return c.rolling(n).std(ddof=0)
        if name in ("upper", "lower"):
            return get("sma", n) + (2 if name == "upper" else -2) * get("std", n)
        if name == "width":
            return 4 * get("std", n) / get("sma", n)
        if name == "vwap_z":
            return _divide(c - get("vwap_day"), get("std", n))
        if name.startswith("vwap_"):
            if name == "vwap_anchor":
                keys = get("bos").fillna(0).ne(0).cumsum()
                valid = keys > 0
            else:
                keys = f.index.normalize()
                if name == "vwap_week":
                    keys = keys - pd.to_timedelta(keys.day_of_week, unit="D")
                valid = keys >= f.index[0]
            return _divide(f.quote.groupby(keys).cumsum(), f.volume.groupby(keys).cumsum()).where(valid)
        if name in ("relative", "count_relative"):
            values = f.quote if name == "relative" else f["count"]
            return _divide(values, values.shift().rolling(n).mean())
        if name == "obv":
            return (np.sign(c.diff().fillna(0)) * f.volume).cumsum()
        if name == "delta":
            return 2 * f.buy - f.volume
        if name == "cvd":
            return get("delta").cumsum()
        if name == "flow":
            return _divide(get("delta"), f.volume)
        if name == "donchian_high":
            return h.shift().rolling(n).max()
        if name == "donchian_low":
            return low.shift().rolling(n).min()
        if name in ("failed_low", "failed_high"):
            pivot, sign = ("support", 1) if name == "failed_low" else ("resistance", -1)
            return _failed_breakout(c, get(pivot), get("bos"), sign, n)
        return _opening(f, step, name)

    def regimes(self):
        if self._regimes is None:
            daily = self._frame(1440).close
            # Los límites inclusivos se comparan con la representación decimal del cierre.
            prices = [Decimal(str(price)) for price in daily]
            trend = ["up" if last * 10 > first * 11 else "down" if last * 10 < first * 9
                     else "flat" if abs(last - first) * 20 <= first else "transition"
                     for first, last in zip(prices, prices[20:])]
            vol = daily.pct_change(fill_method=None).rolling(20).std(ddof=1).iloc[20:] * np.sqrt(365)
            risk = np.select([vol >= .70, vol < .35], ["high", "low"], default="normal")
            labels = pd.DataFrame(dict(trend=trend, volatility=risk),
                                  index=vol.index + pd.Timedelta(days=1), dtype="string")
            self._regimes = labels.reindex(self.index, method="ffill").fillna("unknown")
        return self._regimes
