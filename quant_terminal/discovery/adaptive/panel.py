"""Serie horaria de ejecución, vistas de barras cerradas y etiquetas purgadas."""
from dataclasses import dataclass, replace
from decimal import Decimal as D

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from quant_backtest.data import Candle, MarketData
from ..config import digest
from ..futures.panel import Payment, validate
from .contract import ASSETS, CALIBRATION, GRID, HOUR, RECIPE, experiment, first, windows


def synthetic(config):
    config = experiment(config)
    if config["source"] != "fictitious":
        raise ValueError("Este generador solo acepta calendarios ficticios.")
    scenario, design = config["scenario"], config["design"]
    c = CALIBRATION
    rng = np.random.default_rng([config["seed"], c["scenarios"].index(scenario)])
    start, n = first(design), windows(design,2)[-1][1]
    shape = n, len(ASSETS)+1
    shocks = rng.standard_t(3, shape)/np.sqrt(3) if scenario == "tails" else rng.normal(size=shape)
    v = 0 if scenario == "iid" else c["common_variance"]
    noise = np.sqrt(v)*shocks[:, :1] + np.sqrt(1-v)*shocks[:, 1:]
    moves = c["noise_bp"]*np.clip(noise, -5, 5)
    if scenario == "volatility":
        moves[:n//2] *= .5
        moves[n//2:] *= 1.5
    if scenario == "dependence":
        moves[1:] *= np.where(abs(shocks[:-1,:1]) > .67449, 1.5, .5)
    wave = np.sin(np.arange(n)*2*np.pi/c["period_hours"])
    if scenario in ("positive", "negative", "partial", "friction"):
        size = c["weak_bp"] if scenario == "friction" else c["strong_bp"]
        moves[:, :1 if scenario == "partial" else len(ASSETS)] += (-size if scenario == "negative" else size)*wave[:,None]
    for j,asset in enumerate(ASSETS):
        closes = 100*np.cumprod(1+moves[:,j]/10000)
        quotes = rng.uniform(3e6, 7e6, n)
        marks = closes/(1+5*wave/10000)
        bars, prices, payments = [], [], {}
        a = ma = D(100)
        for i in range(n):
            at = start+i*HOUR
            b, mb, quote = D(str(closes[i])), D(str(marks[i])), D(str(quotes[i]))
            volume = 2*quote/(a+b)
            share = D(str(np.clip(.5+moves[i,j]/500,0,1)))
            bars.append(Candle(at,a,max(a,b)*D("1.001"),min(a,b)*D(".999"),b,volume,quote,1,
                               volume*share,quote*share))
            prices.append(Candle(at,ma,max(ma,mb)*D("1.001"),min(ma,mb)*D(".999"),mb,D(0)))
            if i % 8 == 0:
                payments[i] = Payment(at, D("-.0001") if i%16 else D(".0001"), ma)
            a, ma = b, mb
        identity = digest([config,asset,closes.tolist(),marks.tolist(),quotes.tolist(),"flow-500","alternating-1bp"])
        yield MarketData(asset+"USDT",HOUR,tuple(bars),identity), tuple(prices), payments


def bars(market, marks, step):
    """Solo magnitudes observadas. Esta etapa también sirve para el preflight sin retornos."""
    raw = market.candles
    if (step not in (1,4) or len(raw) != len(marks) or not raw or len(raw)%step
            or raw[0].timestamp.hour%step or any(
                b.taker_buy_base_asset_volume is None or not b.taker_buy_base_asset_volume.is_finite()
                or not 0 <= b.taker_buy_base_asset_volume <= b.volume for b in raw)):
        raise ValueError("Bloque incompleto o volumen comprador inválido.")

    def col(name):
        return np.fromiter((getattr(t,name) for t in raw),float,len(raw)).reshape(-1,step)

    return dict(open=col("open")[:,0], high=col("high").max(axis=1), low=col("low").min(axis=1),
                close=col("close")[:,-1], mark=np.array([float(b.close) for b in marks[step-1::step]]),
                volume=col("volume").sum(axis=1), quote=col("quote_asset_volume").sum(axis=1),
                buy=col("taker_buy_base_asset_volume").sum(axis=1))


def _rolling(values, width, op=np.mean, *, prior=False):
    data = values[:-1] if prior else values
    reduced = op(sliding_window_view(data,width), axis=1)
    return np.pad(reduced, (len(values)-len(reduced),0), constant_values=np.nan)


def vwap(frame, w):
    return _rolling(frame["quote"],w,np.sum)/_rolling(frame["volume"],w,np.sum)


def _lag(a, k):
    return np.pad(a[:-k], (k,0), constant_values=np.nan)


def _features(frame, w, context):
    close, high, low = frame["close"], frame["high"], frame["low"]
    prev = _lag(close,1)
    log1 = 10000*np.log(close/prev)
    true_range = np.maximum(high-low, np.maximum(abs(high-prev),abs(low-prev)))
    amplitude = 10000*(high-low)/close
    mean = _rolling(close,w)
    floor = _rolling(low,w,np.min,prior=True)
    width = _rolling(high,w,np.max,prior=True)-floor
    past = _rolling(amplitude,w,prior=True)
    position = np.divide(close-floor,width,out=np.full_like(close,.5),where=width!=0)
    compression = np.divide(_rolling(amplitude,3,prior=True),past,out=np.ones_like(close),where=past!=0)
    return dict(log1=log1, log6=10000*np.log(close/_lag(close,6)), abs1=abs(log1), range=amplitude,
                trend=10000*np.log(close/_lag(close,w)), rms=np.sqrt(_rolling(log1**2,w)),
                atr=10000*_rolling(true_range,w)/close, slope=10000*(mean/_lag(mean,1)-1),
                deviation=10000*(close/mean-1), vwap=10000*(close/vwap(frame,w)-1),
                position=position, relative=frame["quote"]/_rolling(frame["quote"],w,prior=True),
                compression=compression, basis=10000*(close/frame["mark"]-1),
                flow=2*frame["buy"]/frame["volume"]-1, context=context)


@dataclass(frozen=True,eq=False)
class Panel:
    config: dict
    markets: tuple
    marks: tuple
    funding: tuple
    opens: np.ndarray
    x: dict

    @property
    def hashes(self):
        return {m.symbol:m.sha256 for m in self.markets}

    def prefix(self, end):
        if not 0 < end <= len(self.opens) or end%4:
            raise ValueError("Prefijo de observación no alineado.")
        return Panel(self.config, tuple(replace(m,candles=m.candles[:end]) for m in self.markets),
                     tuple(s[:end] for s in self.marks),
                     tuple({i:p for i,p in f.items() if i < end} for f in self.funding),
                     self.opens[:end].copy(),
                     {(step,w):{k:a[:end//step].copy() for k,a in data.items()}
                      for (step,w),data in self.x.items()})


def assemble(config, series):
    spec = experiment(config)
    design = spec["design"]
    n = windows(design,2)[-1][1]
    rows = list(series)
    if [m.symbol for m,_,_ in rows] != [s+"USDT" for s in ASSETS]:
        raise ValueError("Universo incompleto o fuera del orden de receta.")
    frames = {1:[],4:[]}
    for m, marks, payments in rows:
        validate(m,marks,payments,first(design),n)
        for step in frames:
            frames[step].append(bars(m,marks,step))
    slow = np.stack([f["close"] for f in frames[4]], axis=1)
    context = 10000*np.log(slow/np.pad(slow[:-6],((6,0),(0,0)),constant_values=np.nan))
    x = {}
    for step in frames:
        ctx = context if step == 4 else np.pad(context.repeat(4,axis=0)[:-3],((3,0),(0,0)),constant_values=np.nan)
        for w in GRID["lookbacks"]:
            features = [_features(f,w,ctx[:,j]) for j,f in enumerate(frames[step])]
            x[step,w] = {k:np.stack([one[k] for one in features],axis=1) for k in features[0]}
            for arr in x[step,w].values():
                if not np.isfinite(arr[RECIPE["warmup_hours"]//step:]).all():
                    raise ValueError("Variable causal ausente o no finita.")
                arr.flags.writeable = False
    markets, marks, funding = zip(*rows,strict=True)
    return Panel(spec,markets,marks,funding,np.stack([f["open"] for f in frames[1]],axis=1),x)


def origins(start, stop, step):
    if step not in (1,4) or start < RECIPE["warmup_hours"] or start%step or stop <= start:
        raise ValueError("Origen no autorizado.")
    return np.arange(start+step-1, stop-RECIPE["purge_hours"], step)


def labels(panel, idx, horizon):
    entry = idx+RECIPE["entry"]
    if horizon not in (2,4,8,12,24) or not len(idx) or idx.min() < 0 or entry.max()+horizon >= len(panel.opens):
        raise ValueError("Etiqueta sin madurar.")
    return 10000*(panel.opens[entry+horizon]/panel.opens[entry]-1)
