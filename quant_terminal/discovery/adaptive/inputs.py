"""Puerta sin red. El inventario solo usa calendario, OHLC, volúmenes y pagos."""
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from ..futures import sources
from ..futures.contract import HISTORY
from ..futures.panel import validate
from . import panel
from .contract import ASSETS, GRID, PROTOCOL, RECIPE, RECIPE_SHA, first, read_recipe

SYNTHETIC = "7a5360e303b9247816e7a7ae462aa4b85309a0dd"
CALIBRATION_SHA = "497d01f6c006e87b7ec4349efe40c2c1e36fa3c867838ed8ee939e1360a99dcc"
ELIGIBILITY = Path(__file__).resolve().parents[3]/"results"/"discovery-0.29.0"/"eligibility.json"
ELIGIBILITY_SHA = ""
PREFLIGHT = ""
HOURS = RECIPE["input"]["bars"]
BLOCKED = "Falta la habilitación publicada de ASD-03 o cambió su contenido. Verificá la distribución."


def approved():
    read_recipe()
    try:
        raw = ELIGIBILITY.read_bytes()
        if not PREFLIGHT or sha256(raw).hexdigest()!=ELIGIBILITY_SHA:
            raise ValueError(BLOCKED)
        proof = json.loads(raw)
        if (proof.get("verdict")!="apto" or proof.get("recipe")!=RECIPE_SHA or proof.get("protocol")!=PROTOCOL
                or proof.get("synthetic")!=SYNTHETIC or proof.get("calibration")!=CALIBRATION_SHA
                or proof.get("source_sha256")!=HISTORY["sha256"] or proof.get("design")!="history"
                or proof.get("enabled")!=["1h","4h"] or proof.get("months")!=360
                or [r["symbol"] for r in proof["coverage"]]!=[a+"USDT" for a in ASSETS]):
            raise ValueError(BLOCKED)
    except (OSError,KeyError,TypeError,AttributeError,json.JSONDecodeError) as exc:
        raise ValueError(BLOCKED) from exc
    return proof


def coverage(series):
    if [m.symbol for m,_,_ in series]!=[a+"USDT" for a in ASSETS]:
        raise ValueError("Faltan contratos o cambió el orden de ASD-03.")
    result = []
    for market,marks,payments in series:
        validate(market,marks,payments,first("history"),HOURS)
        row = dict(symbol=market.symbol,sha256=market.sha256,payments=len(payments),
                   proxy=sum(p.mark is None for p in payments.values()),
                   delayed=sum(p.at!=market.candles[i].timestamp for i,p in payments.items()))
        for step in (1,4):
            frame = panel.bars(market,marks,step)
            if not all(np.isfinite(v).all() for v in frame.values()):
                raise ValueError("Valor técnico fuera de rango.")
            row[f"contract_{step}h"] = len(frame["close"])
            row[f"mark_{step}h"] = len(frame["mark"])
            for width in GRID["lookbacks"]:
                values = panel.vwap(frame,width)[width-1:]
                if not (np.isfinite(values)&(values>0)).all():
                    raise ValueError("VWAP incompleto o inválido.")
                row[f"vwap_{step}h_{width}"] = len(values)
        result.append(row)
    return result


def read_originals():
    if (HISTORY["sha256"]!=RECIPE["input"]["manifest_sha256"]
            or HISTORY["assets"]!=ASSETS or HISTORY["design"]!="full"):
        raise ValueError("El inventario ya no coincide con ASD-03.")
    try:
        return list(sources.history(sources.data_root(),HISTORY))
    except OSError as exc:
        raise ValueError("Faltan originales locales o su lectura está bloqueada. Revisá la caché de ASD-02.") from exc


def verified_series():
    proof = approved()
    series = read_originals()
    if coverage(series)!=proof["coverage"]:
        raise ValueError("Las entradas actuales no reproducen la cobertura publicada de ASD-03.")
    return series


def preflight():
    series = verified_series()
    return dict(months=360,source=HISTORY["sha256"],symbols=[m.symbol for m,_,_ in series],
                eligibility=ELIGIBILITY_SHA,preflight=PREFLIGHT)


def evidence():
    return dict(**approved(),preflight_commit=PREFLIGHT,eligibility_sha256=ELIGIBILITY_SHA)
