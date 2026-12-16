"""Políticas congeladas. Ninguna recibe saldo, rutas, cartera ni autoridad de ejecución."""
from dataclasses import dataclass
from functools import lru_cache
from math import exp
from typing import Protocol

import numpy as np

from .market import MarketContext, SCENARIOS, SyntheticPath


@dataclass(frozen=True, slots=True)
class Proposal:
    action: str
    reason: str
    prediction: dict | None = None


class DecisionEngine(Protocol):
    name: str
    version: str

    def decide(self, context: MarketContext) -> Proposal: ...


def _inputs(context):
    if context.source != "synthetic" or context.quality != "ok":
        raise ValueError("Modelo no habilitado para estos datos.")
    return context.values


class Breakout:
    name = "Canal de Donchian · reglas"
    version = "1.0"

    def decide(self, context):
        v = _inputs(context)
        if v["upper"] is None or v["atr"] is None:
            return Proposal("WAIT", "Se necesitan 20 velas anteriores para definir el rango.")
        if v["price"] > v["upper"]:
            return Proposal("ENTER_LONG", "El cierre superó el máximo de las 20 velas anteriores.")
        if v["price"] < v["lower"]:
            return Proposal("ENTER_SHORT", "El cierre cayó por debajo del mínimo de las 20 velas anteriores.")
        if min(v["upper"]-v["price"], v["price"]-v["lower"]) < v["atr"]/4:
            return Proposal("WATCH", "El precio está cerca del límite del rango. Falta una ruptura al cierre.")
        return Proposal("WAIT", "El cierre sigue dentro del rango de las 20 velas anteriores.")


def _design(change, momentum):
    return (1., float(change)/10, float(momentum)/20)


def probability(weights, inputs):
    z = sum(a*b for a, b in zip(weights, _design(**inputs)))
    return 1/(1+exp(-max(-35, min(z, 35))))


def _sample(stream):
    rows, labels = [], []
    for case in SCENARIOS[:4]:
        path = SyntheticPath(f"fit/{stream}/{case}", case, 100)
        prices = [float(path.advance()) for _ in range(604)]
        for t in range(3, len(prices)-1):
            rows.append(_design((prices[t]/prices[t-1]-1)*10000, (prices[t]/prices[t-3]-1)*10000))
            labels.append(prices[t+1] > prices[t])
    return np.array(rows), np.array(labels, dtype=float)


def _fit(x, y):
    w = np.zeros(x.shape[1])
    for _ in range(100):
        p = 1/(1+np.exp(-np.clip(x@w, -35, 35)))
        w -= .25*(x.T@(p-y)/len(y))
    return w


@lru_cache(maxsize=1)
def fit_model():
    """Ajuste, recalibración logística y medición separados por construcción."""
    streams = ("train-26", "calibration-26", "test-26")
    coefficients = _fit(*_sample(streams[0]))
    x, y = _sample(streams[1])
    a, b = _fit(np.column_stack((np.ones(len(x)), x@coefficients)), y)
    weights = coefficients*b
    weights[0] += a
    x, y = _sample(streams[2])
    p = 1/(1+np.exp(-np.clip(x@weights, -35, 35)))
    bins = []
    for i in range(5):
        chosen = (p >= i/5) & (p < (i+1)/5)
        if chosen.any():
            bins.append(dict(n=int(chosen.sum()), forecast=float(p[chosen].mean()),
                             observed=float(y[chosen].mean())))
    return dict(weights=tuple(map(float, weights)), streams=streams, evaluated=len(y),
                brier=float(((p-y)**2).mean()), bins=bins)


class Logistic:
    name = "Regresión logística · sintética"
    version = "1.0"

    def __init__(self):
        self.weights = fit_model()["weights"]

    def decide(self, context):
        v = _inputs(context)
        if v["momentum"] is None or v["atr"] is None:
            return Proposal("WAIT", "Faltan cierres para medir el movimiento y el rango.")
        inputs = {key: float(v[key]) for key in ("change", "momentum")}
        p = probability(self.weights, inputs)
        pred = dict(model=self.name, version=self.version, event="close[t+1] > close[t]",
                    inputs=inputs, scope="synthetic", probability=p)
        if p >= .65:
            return Proposal("ENTER_LONG", "La estimación de subida del próximo cierre alcanzó el umbral de 65 %.", pred)
        if p <= .35:
            return Proposal("ENTER_SHORT", "La estimación de subida del próximo cierre fue de 35 % o menos.", pred)
        return Proposal("WAIT", "La estimación quedó entre los umbrales de 35 % y 65 %.", pred)


MODELS = {"rules": Breakout, "logistic": Logistic}
