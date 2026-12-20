"""Pronóstico acotado al prefijo de cada trabajador. Contexto y dirección son filtros separados."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from ..adaptive.contract import RECIPE
from ..adaptive.panel import labels, origins
from ..adaptive.search import _fit, _rule

_RAW = Path(__file__).with_name("methods.json").read_bytes()
METHODS_SHA = sha256(_RAW).hexdigest()
METHODS = json.loads(_RAW)
REGIMES = METHODS["regimes"]
_STATS = dict(hits=0, misses=0, fits=0, predictions=0)


def cache_stats():
    return _STATS.copy()


@lru_cache(maxsize=1)
def _partition(panel):
    # La identidad del prefijo validado es privada del proceso. Cambiar de panel libera la caché.
    return {}


def _raw(panel, rule, start, stop):
    step, h, w = rule["step"], rule["horizon"], rule["lookback"]
    key = (METHODS_SHA, RECIPE["seed"], start, stop, step, h, w, rule["family"], rule["model"], rule["level"])
    cache = _partition(panel)
    if key in cache:
        _STATS["hits"] += 1
        return cache[key]
    x = panel.x[step,w]
    train = origins(RECIPE["warmup_hours"],start,step)
    test = origins(start,stop,step)
    if not len(train) or not len(test) or stop>len(panel.opens):
        raise ValueError("Partición sin cobertura suficiente.")
    names = rule["columns"]
    info = dict(samples=int(len(train)*len(panel.markets)), last_exit=int(train[-1])+2+h,
                first_origin=int(train[0]),last_origin=int(train[-1]),trained=rule["model"]!="rule",
                vol_limits=np.percentile(x["rms"][train//step],REGIMES["vol_percentiles"]).tolist())
    if info["trained"]:
        def matrix(idx):
            return np.column_stack([x[name][idx//step].ravel() for name in names])
        values = _fit(rule,matrix(train),labels(panel,train,h).ravel(),matrix(test),info)
        pred = values.reshape(len(test),len(panel.markets))
        _STATS["fits"] += 1
    else:
        pred = _rule(rule["family"],{k:x[k][test//step] for k in names})
    if not np.isfinite(pred).all():
        raise ValueError("Pronóstico no finito.")
    _STATS["misses"] += 1
    _STATS["predictions"] += pred.size
    cache[key] = pred.round(8),info
    return cache[key]


def _side(values, side):
    if side == "both":
        return values
    return np.where(values>0 if side=="long" else values<0,values,0.)


def predict(panel, rule, start, stop):
    step, w = rule["step"], rule["lookback"]
    raw, info = _raw(panel,rule,start,stop)
    idx = origins(start,stop,step)//step
    x = panel.x[step,w]
    rms = x["rms"][idx]
    lo, hi = info["vol_limits"]
    strength = np.divide(x["trend"][idx], np.sqrt(w)*rms, out=np.zeros_like(rms), where=rms>0)
    market = x["context"][idx].mean(axis=1)[:,None]
    activity = x["relative"][idx]
    valid = ((rms>0) & np.isfinite(rms) & np.isfinite(strength)
             & np.isfinite(activity) & np.isfinite(market))
    up, down = strength>=REGIMES["min_strength"], strength<=-REGIMES["min_strength"]
    flat = ~(up|down)
    active = activity>=REGIMES["active_ratio"]
    masks = dict(any=valid, trend=(up|down)&(raw*strength>0), range=flat,
                 quiet=rms<=lo, active=active, market=market*raw>0)
    allow = masks[rule["context"]]
    ungated = _side(raw,rule["side"])
    pred = np.where(valid & allow,ungated,0.)
    masks = dict(up=up, down=down, sideways=flat, low_vol=rms<=lo, high_vol=rms>hi,
                 normal_vol=(rms>lo)&(rms<=hi), active=active, inactive=~active,
                 market_up=market>0, market_down=market<0)
    counts = {k:int((v&valid).sum()) for k,v in masks.items()}
    counts["unknown"] = int((~valid).sum())
    flags = np.where(~valid,3,np.where(raw!=ungated,2,np.where(~allow,1,0)))
    filters = [(None,"context","side","unknown")[i] for i in flags.ravel().tolist()]
    return pred,info,counts,filters,np.where(valid,ungated,0.)


def forecast(panel, rule, start, stop):
    return predict(panel,rule,start,stop)[:2]


def mechanism(panel, rule, start, stop):
    step = rule["step"]
    idx = origins(start,stop,step)//step
    x = panel.x[step,rule["lookback"]]
    family = rule["family"]
    if family=="continuation":
        r = x["log6"][idx]
    elif family=="reversion":
        r = -x["vwap"][idx]
    elif family=="expansion":
        log, pos = x["log1"][idx],x["position"][idx]
        rupture = ((pos>1)&(log>0)) | ((pos<0)&(log<0))
        r = np.where(rupture&(x["relative"][idx]>=1),log,0.)
    elif family=="basis":
        r = x["log1"][idx]
    else:
        r = x["trend"][idx]
    return _side(r.round(8),rule["side"])
