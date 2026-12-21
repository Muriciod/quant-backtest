"""Precios ficticios. Los nueve casos comunes comparten el generador con ASD-04."""
from dataclasses import replace

import numpy as np

from ..alpha import calibration as old
from ..config import ASSETS
from .contract import SCENARIOS, windows
from .data import aggregate


def series(spec):
    rows = list(old.synthetic(spec))
    for j,asset in enumerate(ASSETS):
        i = (j-spec["seed"])%5 if spec["scenario"]=="partial" else j
        market,marks,payments = rows[i]
        yield replace(market,symbol=asset+"USDT"),marks,payments


def drift(spec,h):
    case = spec["scenario"]
    if case in old.SCENARIOS:
        return np.roll(old._drift(spec,h),spec["seed"]%5,axis=-1)
    cycle = (h-18)//48
    pulse = 40.*((h-18)%48<12)
    if case=="both":
        pulse *= 1-2*(cycle%2)
    elif case=="rare":
        pulse *= cycle%4==0
    elif case=="interaction":
        pulse *= (1-2*(cycle%2))*(1-2*((cycle//2)%2))
    elif case=="decay":
        pulse *= 1-h/windows(spec["design"],2)[-1][1]
    elif case=="small":
        pulse *= .05
    elif case=="gap":
        pulse *= 0
    return np.repeat(pulse[...,None],5,axis=-1)


def frames(spec,rows=None):
    if spec["source"]!="synthetic" or spec["scenario"] not in SCENARIOS:
        raise ValueError("Generador exclusivamente ficticio.")
    demo = spec["design"]=="demo"
    case = spec["scenario"]
    if demo and case in old.SCENARIOS:
        from ..adaptive.panel import bars
        entries = []
        for market,marks,pay in rows if rows is not None else series(spec):
            f = bars(market,marks,1)
            f.pop("mark")
            for k in ("open","high","low","close"):
                f["mark_"+k] = np.array([float(getattr(m,k)) for m in marks])
            for k in ("funding","funding_mark","funding_delay_ms"):
                f[k] = np.zeros(len(marks))
            for i,p in pay.items():
                f["funding"][i],f["funding_mark"][i] = p.rate,p.mark
            entries.append(f)
        hourly = {k:np.stack([a[k] for a in entries],axis=1) for k in entries[0]}
        return {60:hourly,240:aggregate(hourly,4)}

    per = 1 if demo else 12
    n = windows(spec["design"],2)[-1][1]*per
    h = np.arange(n)//per
    rng = np.random.default_rng([spec["seed"],SCENARIOS.index("positive" if case=="redundant" else case)])
    z = rng.standard_t(3,(n,6))/np.sqrt(3) if case=="tails" else rng.normal(size=(n,6))
    v = 0 if case=="iid" else .6
    noise = np.sqrt(v)*z[:,:1]+np.sqrt(1-v)*z[:,1:]
    moves = 35*np.clip(noise,-5,5)/np.sqrt(per)
    if case=="dependence":
        moves[1:] *= np.where(abs(z[:-1,:1])>.67449,1.5,.5)
    moves += drift(spec,h)/per
    if case=="gap":
        moves[200*per::120*per] -= 1500
    close = 100*np.cumprod(1+moves/10000,axis=0)
    mark = close/(1+5*np.sin(h[:,None]*2*np.pi/48)/10000)
    if case=="gap":
        mark[200*per::120*per] *= .85
    quote = rng.uniform(3e6,7e6,(n,5))/per
    if case=="stress":
        quote *= .05
    f = dict(quote=quote,funding=np.zeros_like(close),funding_mark=np.zeros_like(close),
             funding_delay_ms=np.zeros_like(close))
    for prefix,p in (("",close),("mark_",mark)):
        a = np.vstack([np.full(5,100.),p[:-1]])
        f[prefix+"open"],f[prefix+"close"] = a,p
        f[prefix+"high"] = np.maximum(a,p)*1.001
        f[prefix+"low"] = np.minimum(a,p)*.999
    f["volume"] = 2*quote/(f["open"]+close)
    f["buy"] = f["volume"]*np.clip(.5+moves/500,0,1)
    f["funding"][::8*per] = .002 if case=="stress" else .0001
    if case!="stress":
        f["funding"][8*per::16*per] *= -1
    f["funding_mark"][::8*per] = f["mark_open"][::8*per]
    hourly = f if demo else aggregate(f,12)
    fine = {} if demo else {5:f,15:aggregate(f,3)}
    return fine | {60:hourly,240:aggregate(hourly,4)}
