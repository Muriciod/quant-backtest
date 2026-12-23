"""ASD-07. Una serie por activo con ventanas independientes en cada tramo UTC."""
from dataclasses import dataclass
import warnings

import numpy as np
import pandas as pd

from . import data

MINIMUM = dict(logit=64, ridge=64, tree=128, boost=256, hist=256)
FEATURES = ("roc:6", "rsi:14", "relative:20", "flow", "width:20", "vol_pct:50")


def _recent(counts, step):
    if step <= 60:
        remaining = 4096
        for i in reversed(range(len(counts))):
            counts[i] = min(counts[i], remaining)
            remaining -= counts[i]
    return counts


def _plan(panels, name, horizon, cutoff):
    if not panels or name not in MINIMUM or type(horizon) is not int or not 1 <= horizon <= 168:
        raise ValueError("Faltan tramos o el modelo y horizonte están fuera del registro.")
    step = panels[0].step
    if type(cutoff) is not int or cutoff % (step * data.MINUTE) or cutoff > data.stamp(2024):
        raise ValueError("Corte fuera de la cuadrícula UTC o posterior al inicio del exterior.")
    days = None if step == 1440 else 730 if step == 240 else 365
    end = pd.Timestamp(cutoff, unit="ms", tz="UTC")
    start = end - pd.Timedelta(days=days) if days else None
    warm = max(62, 10080 // step)  # ATR(14) y rango de 50 ATR, con una semana de contexto.
    spans = []
    previous = None
    for p in panels:
        idx = p.index
        if p.step != step or previous is not None and idx[0] <= previous:
            raise ValueError("Se requieren tramos cronológicos disjuntos de igual temporalidad.")
        previous = idx[-1]
        if idx[0] >= end:
            continue
        left = max(warm, int(idx.searchsorted(start))) if start is not None else warm
        right = int(idx.searchsorted(end)) - horizon - 2
        spans.append((p, left, max(left, right)))
    counts = [right - left for _, left, right in spans]
    capacity = sum(counts)
    samples = sum(_recent(counts, step))
    ok = samples >= MINIMUM[name]
    info = dict(model=name, step=step, cutoff=cutoff, window_days=days, warmup=warm,
                horizon=horizon, purge=horizon + 2, segments=len(spans), segment_samples=counts,
                capacity=capacity, samples=samples, minimum=MINIMUM[name], eligible=ok,
                reason=None if ok else "prefijo insuficiente tras calentamiento y purga")
    return spans, info


def availability(panels, name, horizon, cutoff):
    """Cota de ejemplos por calendario, sin consultar precios ni etiquetas."""
    return _plan(panels, name, horizon, cutoff)[1]


def _valid(panel, start, end):
    if end <= start:
        return np.empty(0, dtype=int)
    valid = np.ones(end - start, dtype=bool)
    for key in FEATURES:
        valid &= np.isfinite(panel.get(key).to_numpy()[start:end])
    return np.flatnonzero(valid) + start


def _features(panel, rows):
    return np.column_stack([panel.get(key).to_numpy()[rows] for key in FEATURES])


@dataclass
class _Filter:
    info: dict
    model: object = None
    scaler: object = None

    def predict(self, panel, start, end):
        """Devuelve los lados admitidos para [start, end) sin modificar el ajuste."""
        if (panel.step != self.info["step"] or not 0 <= start < end <= len(panel.index)
                or int(panel.index[start].timestamp() * 1000) < self.info["cutoff"]):
            raise ValueError("Predicción fuera del intervalo o anterior al corte de ajuste.")
        side = np.zeros(end - start, dtype=np.int8)
        info = self.info | dict(first_test=int(panel.index[start].timestamp()), predictions=0,
                                abstentions=len(side), evaluated=0, shift=None,
                                brier=None, simple_brier=None, mse=None, simple_mse=None)
        if not info["eligible"]:
            return side, info
        rows = _valid(panel, max(start, info["warmup"]), end)
        if not len(rows):
            return side, info | dict(eligible=False, reason="sin variables completas para predecir")
        x = _features(panel, rows)
        ridge = info["model"] == "ridge"
        try:
            test = self.scaler.transform(x)
            pred = self.model.predict(test) if ridge else self.model.predict_proba(test)[:, 1] - .5
        except (ArithmeticError, RuntimeError, ValueError) as error:
            return side, info | dict(eligible=False, prediction_failed=True, reason=f"fallo de predicción ({type(error).__name__})")
        if not np.isfinite(pred).all():
            return side, info | dict(eligible=False, prediction_failed=True, reason="pronóstico no finito")
        threshold = .002 if ridge else .05
        side[rows - start] = np.where(abs(pred) >= threshold, np.sign(pred), 0)
        info.update(predictions=len(rows), abstentions=len(side) - int(np.count_nonzero(side)),
                    shift=float(abs(test.mean(axis=0)).max()))

        # El contraste descriptivo usa solo desenlaces cerrados dentro de esta partición.
        horizon = info["horizon"]
        known = rows + 2 + horizon < end
        entries = rows[known] + 2
        info["evaluated"] = len(entries)
        if len(entries):
            opens = panel.frames[panel.step].open.to_numpy()
            realized = opens[entries + horizon] / opens[entries] - 1
            simple = x[known, 0]  # ROC de seis velas ya cerradas.
            if ridge:
                info["mse"] = float(np.mean((pred[known] - realized) ** 2))
                info["simple_mse"] = float(np.mean((simple - realized) ** 2))
            else:
                labels = (realized > 0).astype(float)
                info["brier"] = float(np.mean((pred[known] + .5 - labels) ** 2))
                info["simple_brier"] = float(np.mean((np.where(simple > 0, .55, .45) - labels) ** 2))
        return side, info


def fit(panels, name, horizon, cutoff):
    """Ajusta una sola vez con etiquetas cerradas en su propio tramo antes del corte."""
    spans, info = _plan(panels, name, horizon, cutoff)
    usable = [_valid(p, left, right) for p, left, right in spans]
    sizes = [len(rows) for rows in usable]
    missing = info["capacity"] - sum(sizes)
    counts = _recent(sizes, info["step"])
    info.update(samples=sum(counts), segment_samples=counts, missing=missing, classes=None,
                class_counts=None, fits_ok=0, fits_failed=1, eligible=False)
    if info["samples"] < info["minimum"]:
        info["reason"] = info["reason"] or "observaciones insuficientes con variables completas"
        return _Filter(info)

    features, targets = [], []
    for (p, _, _), valid, count in zip(spans, usable, counts):
        if not count:
            continue
        rows = valid[-count:]
        entries = rows + 2
        exits = entries + horizon
        opens = p.frames[p.step].open.to_numpy()
        features.append(_features(p, rows))
        targets.append(opens[exits] / opens[entries] - 1)
        info["last_label"] = int(p.index[exits[-1]].timestamp())
    target = np.concatenate(targets)
    if not np.isfinite(target).all():
        return _Filter(info | dict(reason="etiqueta no finita"))
    labels = (target > 0).astype(int)
    positive = int(labels.sum())
    classes = [len(labels) - positive, positive]
    info.update(class_counts=classes, classes=sum(n > 0 for n in classes), positive=float(labels.mean()))
    if name == "ridge" and target.min() == target.max():
        return _Filter(info | dict(reason="objetivo sin variación"))
    if name != "ridge" and min(classes) < 8:
        return _Filter(info | dict(reason="menos de ocho observaciones en una clase"))

    from sklearn.ensemble import GradientBoostingClassifier, HistGradientBoostingClassifier
    from sklearn.exceptions import ConvergenceWarning
    from sklearn.linear_model import LogisticRegression, Ridge
    from sklearn.preprocessing import StandardScaler
    from sklearn.tree import DecisionTreeClassifier

    seed = dict(random_state=3306)
    model = dict(logit=LogisticRegression(max_iter=200, C=.1, **seed), ridge=Ridge(alpha=10),
                 tree=DecisionTreeClassifier(max_depth=3, min_samples_leaf=24, **seed),
                 boost=GradientBoostingClassifier(n_estimators=16, max_depth=2, **seed),
                 hist=HistGradientBoostingClassifier(max_iter=16, max_leaf_nodes=7, early_stopping=False, **seed))[name]
    scaler = StandardScaler()
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", ConvergenceWarning)
            model.fit(scaler.fit_transform(np.vstack(features)), target if name == "ridge" else labels)
    except (ConvergenceWarning, ArithmeticError, RuntimeError, ValueError) as error:
        return _Filter(info | dict(reason=f"fallo de ajuste ({type(error).__name__})"))
    info.update(eligible=True, fits_ok=1, fits_failed=0, mean=scaler.mean_.tolist(), scale=scaler.scale_.tolist())
    return _Filter(info, model, scaler)
