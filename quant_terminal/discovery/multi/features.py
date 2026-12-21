"""Indicadores y estructura disponibles al cierre de cada barra nativa de ASD-05."""
import numpy as np
import pandas as pd

from ..config import ASSETS
from .contract import RECIPE

GRAMMAR = RECIPE["grammar"]


def lag(a, k=1, fill=np.nan):
    b = np.full(a.shape,fill,dtype=a.dtype if fill == 0 else float)
    b[k:] = a[:-k]
    return b


def _ratio(a,b,default=np.nan):
    return np.divide(a,b,out=np.full(a.shape,default,float),where=b>0)


def _ema(a,n):
    return pd.DataFrame(a).ewm(span=n,adjust=False,min_periods=n).mean().to_numpy()


def _rolling(a,n=20):
    return pd.DataFrame(a).rolling(n)


def _mean(a,n=20):
    return _rolling(a,n).mean().to_numpy()


def _session(a,bars):
    return pd.DataFrame(a).groupby(np.arange(len(a))//bars).cumsum().to_numpy()


def direction(long,short):
    return long.astype(np.int8)-short.astype(np.int8)


def _cross(diff):
    prev = lag(diff)
    return direction((prev<=0)&(diff>0),(prev>=0)&(diff<0))


def _last(events):
    return pd.DataFrame(events).ffill().to_numpy()


def _zone(x, name, signal, floor, ceiling, high, low, close):
    # La zona se publica al confirmarse. La primera visita la consume aun cuando el cierre no confirma.
    i = np.arange(len(close),dtype=np.int32)[:,None]
    born = np.maximum.accumulate(np.where(signal!=0,i,-1),axis=0)
    lo = _last(np.where(signal!=0,floor,np.nan))
    hi = _last(np.where(signal!=0,ceiling,np.nan))
    side = np.take_along_axis(signal,born.clip(min=0),axis=0)
    touched = (i>born)&np.where(side>0,low<=hi,high>=lo)
    visit = np.maximum.accumulate(np.where(touched,i,-1),axis=0)
    active = (born>=0)&(i-born<=GRAMMAR["zone_life"])&(lag(visit,fill=-1)<born)
    long = (side>0)&(close>hi)&((low>=lo)|(name=="breakout"))
    short = (side<0)&(close<lo)&((high<=hi)|(name=="breakout"))
    x[name] = signal
    x[name+"_lo"] = np.where(active,lo,np.nan)
    x[name+"_hi"] = np.where(active,hi,np.nan)
    x[name+"_retest"] = direction(long,short)*active*touched


def _structure(x,o,h,l,c):
    k = GRAMMAR["swing_k"]
    tol = GRAMMAR["tolerance_bp"]/10000
    for a,name in ((h,"swing_high"),(-l,"swing_low")):
        middle = lag(a,k)
        pivot = (middle>lag(_rolling(a,k).max().to_numpy(),k+1)) & (middle>_rolling(a,k).max().to_numpy())
        level = _last(np.where(pivot,abs(middle),np.nan))
        x[name] = level
        equal = abs(level/lag(level)-1)<=tol
        x[name+"_equal"] = _last(np.where(pivot,equal,np.nan))==1
    high,low = x["swing_high"],x["swing_low"]
    x["equal"] = direction(x["swing_low_equal"],x["swing_high_equal"])
    mid = (high+low)/2
    x["discount"] = direction((high>low)&(c<mid),(high>low)&(c>mid))
    high,low = lag(high),lag(low)
    prev = lag(c)
    bos = direction((prev<=high)&(c>high),(prev>=low)&(c<low))
    x["bos"] = bos
    x["choch"] = bos*(lag(_last(np.where(bos!=0,bos,np.nan)))==-bos)
    x["sweep"] = direction((l<low)&(c>low),(h>high)&(c<high))
    level = np.where(bos>0,high,low)
    _zone(x,"breakout",bos,level,level,h,l,c)
    h2,l2 = lag(h,2),lag(l,2)
    body = c-o
    gap = direction((l>=h2*(1+tol))&(lag(body)>0),(h<=l2*(1-tol))&(lag(body)<0))
    _zone(x,"fvg",gap,np.where(gap>0,h2,h),np.where(gap>0,l,l2),h,l,c)
    block = bos*(lag(body)*bos<0)*(body*bos>=x["atr"])*(body*bos>0)
    _zone(x,"block",block,lag(l),lag(h),h,l,c)


def features(frame,step):
    o,h,l,c,v,q,buy,mark = [frame[k] for k in (
        "open","high","low","close","volume","quote","buy","mark_close")]
    prev = lag(c)
    change = c-prev
    tr = np.fmax(h-l,np.maximum(abs(h-prev),abs(l-prev)))
    sma = _mean(c)
    std = _rolling(c).std(ddof=0).to_numpy()
    width = 4*std/sma
    fast,slow = _ema(c,8),_ema(c,21)
    macd = _ema(c,12)-_ema(c,26)
    vwap = _ratio(_mean(q),_mean(v))
    bars = 1440//step
    session = _ratio(_session(q,bars),_session(v,bars))
    reclaim = _cross(c-session)
    reclaim[::bars] = 0
    rsi = 100*_ratio(_mean(np.maximum(change,0),14),_mean(abs(change),14),.5)
    rsi[:14] = np.nan
    vol = _rolling(c/prev-1).std(ddof=0).to_numpy()
    relative = _ratio(q,lag(_mean(q)),0)
    flow = _ratio(2*buy-v,v,0)
    basis = c/mark-1
    channel = direction(c>lag(_rolling(h).max().to_numpy()),c<lag(_rolling(l).min().to_numpy()))
    x = dict(ema8=fast,ema21=slow,sma20=sma,macd=macd,histogram=macd-_ema(macd,9),
             rsi=rsi,atr=_mean(tr,14),vwap=vwap,session=session,upper=sma+2*std,lower=sma-2*std,
             width=width,vol=vol,volatile=vol>_mean(vol),roc=c/lag(c,6)-1,slope=sma/lag(sma)-1,
             relative=relative,flow=flow,basis=basis,deviation=_ratio(c,vwap,1)-1,
             cross=_cross(fast-slow),reclaim=reclaim,donchian=channel,
             expansion=channel*(lag(width)<lag(_mean(width))),
             pullback=direction((fast>slow)&(c<fast),(fast<slow)&(c>fast)),
             reversion=direction(c<sma-2*std,c>sma+2*std))
    _structure(x,o,h,l,c)
    return x


class Panel:
    def __init__(self,frames):
        self.frames = {}
        self.x = {}
        self.cache = {}
        if not frames or len({step*len(a["close"]) for step,a in frames.items()}) != 1:
            raise ValueError("Relojes no alineados.")
        for step,frame in frames.items():
            n = len(frame["close"])
            if not n or str(step) not in GRAMMAR["horizons"]:
                raise ValueError("Frecuencia o tamaño inválido.")
            for k in ("open","high","low","close","mark_close","volume","quote","buy"):
                a = frame.get(k)
                if (a is None or a.shape != (n,len(ASSETS)) or not np.isfinite(a).all()
                        or (a<0 if k in ("volume","quote","buy") else a<=0).any()):
                    raise ValueError("Datos incompletos o inválidos en "+k)
            if ((frame["buy"]>frame["volume"]).any()
                    or (frame["low"]>np.minimum(frame["open"],frame["close"])).any()
                    or (frame["high"]<np.maximum(frame["open"],frame["close"])).any()):
                raise ValueError("Rango o volumen comprador inconsistente.")
            self.x[step] = features(frame,step)
            self.frames[step] = frame | {"atr":self.x[step]["atr"]}

    def detail(self,step,i,j):
        raw = self.frames[step]
        values = {k:raw[k] for k in ("open","high","low","close","mark_close","volume")} | self.x[step]
        return {k:float(a[i,j]) if np.isfinite(a[i,j]) else None for k,a in values.items()}
