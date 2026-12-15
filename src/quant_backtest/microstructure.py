"""Flujo ejecutado intradiario. Tiempos en milisegundos UTC, volumen en activo base."""
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import numpy as np
import pandas as pd

from .context import Structure
from .data import Candle
from .engine import RESEARCH_END

MINUTE = 60_000
DAY = 1440 * MINUTE
LIMIT = int(RESEARCH_END.timestamp()) * 1000
OHLCV = dict(open="first", high="max", low="min", close="last", volume="sum",
             buy="sum", quote="sum", buy_quote="sum", trades="sum")


def units(values, scale):
    """Enteros a precisión pilotada. Nunca cambiar de nivel redondeando un tick."""
    raw = values.to_numpy(dtype=float) * scale
    if (not np.isfinite(raw).all() or (raw < 1).any() or (raw > 2**53).any()
            or not np.allclose(raw, np.rint(raw), rtol=0, atol=1e-5)):
        raise ValueError("precio o cantidad fuera de precisión")
    return np.rint(raw).astype("int64")


def reduce_prints(x, start):
    if (start % DAY or start+DAY > LIMIT or x.empty or x.is_buyer_maker.dtype != bool
            or x.time.dtype.kind not in "iu" or not x.time.is_monotonic_increasing
            or x.time.iloc[0] < start or x.time.iloc[-1] >= start+DAY):
        raise ValueError("lado o reloj inválido")
    price = units(x.price, 100000)
    qty = units(x.qty, 10000)
    buy = np.where(x.is_buyer_maker, 0, qty)
    minute = (x.time.to_numpy()-start)//MINUTE
    if int(price.max()) * int(qty.sum()) > np.iinfo(np.int64).max:
        raise ValueError("nominal fuera de capacidad de bloque")
    data = pd.DataFrame(dict(minute=minute, price=price, qty=qty, buy=buy, sell=qty-buy,
                             quote=price*qty, buy_quote=price*buy))
    levels = data.groupby(["minute","price"], as_index=False)[["buy","sell"]].sum()
    bars = data.groupby("minute").agg(open=("price","first"), high=("price","max"),
        low=("price","min"), close=("price","last"), volume=("qty","sum"), buy=("buy","sum"),
        quote=("quote","sum"), buy_quote=("buy_quote","sum"), trades=("qty","size"))
    for name in ("open","high","low","close"):
        bars[name] = bars[name]/100000
    for name in ("volume","buy"):
        bars[name] = bars[name]/10000
    for name in ("quote","buy_quote"):
        bars[name] = bars[name]/1e9
    return bars, levels


def combine(parts):
    bars, levels = zip(*parts)
    return pd.concat(bars).groupby(level=0).agg(OHLCV), pd.concat(levels, ignore_index=True)


def reconcile(bars, original, strict=True):
    current = bars.reindex(original.index)
    errors = {c:int((~np.isclose(current[c], original[c], rtol=0, atol=1e-6)).sum())
              for c in OHLCV}
    if strict and (any(errors.values()) or not bars.index.equals(original.index)):
        raise ValueError(f"divergencia con OHLCV por minuto {errors}")
    return errors


def footprint(levels, width):
    if width not in (1,5,15):
        raise ValueError("temporalidad inválida")
    x = levels.assign(minute=levels.minute//width*width)
    x = x.groupby(["minute","price"], as_index=False)[["buy","sell"]].sum()
    x["price"] = x.price/100000
    volume = x.buy+x.sell
    x["delta"] = (x.buy-x.sell)/10000
    x["imbalance"] = np.select([x.buy >= 3*x.sell, x.sell >= 3*x.buy], [1,-1], default=0)
    groups = volume.groupby(x.minute)
    x["poc"] = False
    x.loc[groups.idxmax(), "poc"] = True
    x["share"] = volume/groups.transform("sum")
    for side in ("buy","sell"):
        x[side] = x[side]/10000
    return x


def features(minutes, levels, start, width):
    if (width not in (1,5,15) or start % DAY or start+DAY > LIMIT
            or len(minutes) % width or len(minutes)>1440
            or not minutes.index.equals(pd.RangeIndex(len(minutes)))):
        raise ValueError("tramo incompleto o reservado")
    b = minutes.groupby(minutes.index//width*width).agg(OHLCV)
    b["time"] = start+(b.index+width)*MINUTE
    b["sell"] = b.volume-b.buy
    b["delta"] = b.buy-b.sell
    b["cvd"] = b.delta.cumsum()
    b["relative_delta"] = b.delta/b.volume
    b["pressure_change"] = b.relative_delta.diff()
    b["relative_volume"] = b.volume/b.volume.shift().rolling(20).mean()
    b["vwap"] = b.quote.cumsum()/b.volume.cumsum()
    b["range_bp"] = (b.high-b.low)/b.open*10000
    b["displacement"] = (b.close-b.open)/(b.high-b.low).shift().rolling(20).mean().replace(0,np.nan)
    b["divergence"] = np.sign(b.close.diff(5)).where(b.close.diff(5)*b.cvd.diff(5)<0,0)
    b.loc[b.index < 5*width,"divergence"] = np.nan
    for direction, side in ((1,"buy"),(-1,"sell")):
        pressure = direction*b.relative_delta
        b[side+"_stall"] = ((pressure>=.4) & (b.relative_volume>=1.5)
                            & (direction*b.displacement<=.25))
        b[side+"_fade"] = ((pressure.shift()>=.4) & (pressure<.2)
                           & (direction*b.close.diff()<=0))
    b = b.join(levels[levels.poc].set_index("minute")[["price","share"]].rename(
        columns={"price":"poc","share":"poc_share"}),validate="one_to_one")
    if b.poc.isna().any():
        raise ValueError("falta POC")
    structure = Structure(width=2,interval=timedelta(minutes=width))
    points = []
    for row in b.itertuples():
        stamp = datetime.fromtimestamp((row.time-width*MINUTE)/1000, UTC)
        candle = Candle(stamp, *(Decimal(str(v)) for v in
                                (row.open,row.high,row.low,row.close,row.volume)))
        state = structure.update(candle)
        points.append((state.low,state.high,state.event,state.sweep))
    b[["support","resistance","structure","sweep"]] = pd.DataFrame(points,index=b.index)
    return b


def interest(stamps, oi, prices):
    t = np.asarray(stamps)
    if (len(t)==0 or t[0]%(5*MINUTE) or not np.all(np.diff(t)==5*MINUTE)
            or t[-1]+5*MINUTE>LIMIT or not np.isfinite(oi).all() or (np.asarray(oi)<=0).any()):
        raise ValueError("reloj o interés abierto inválido")
    x = pd.DataFrame(dict(oi_time=t, available=t+5*MINUTE, oi=np.asarray(oi)))
    x["oi_change"] = x.oi.diff()
    x["oi_return"] = x.oi.pct_change(fill_method=None)
    past = x.oi_return.shift().rolling(20)
    x["oi_z"] = (x.oi_return-past.mean())/past.std().replace(0,np.nan)
    move = pd.Series(prices).reset_index(drop=True).diff()
    x["quadrant"] = [None if pd.isna(p) or pd.isna(q) else
                     "P"+"-0+"[int(np.sign(p))+1]+" OI"+"-0+"[int(np.sign(q))+1]
                     for p,q in zip(move,x.oi_change,strict=True)]
    return x


def asof(times, samples):
    return pd.merge_asof(pd.DataFrame({"time":times.to_numpy()}), samples,
                         left_on="time",right_on="available",tolerance=5*MINUTE-1)


def post_quotes(x, start):
    """Primera actualización válida posterior a cada frontera. Excluye el mismo ms."""
    if start % DAY or start+DAY>LIMIT:
        raise ValueError("día inválido")
    bid, ask = x.best_bid_price, x.best_ask_price
    t, e = x.transaction_time, x.event_time
    valid = ((bid>0) & (ask>bid) & (x.best_bid_qty>0) & (x.best_ask_qty>0)
             & (t>=start) & (e>=t) & (e<start+DAY) & np.isfinite(x).all(axis=1))
    boundary = t//MINUTE*MINUTE
    keep = valid & (t>boundary) & (e<=boundary+2000)
    y = x[keep].copy()
    y["time"] = boundary[keep]
    y = y.drop_duplicates("time").copy()
    y["mid"] = (y.best_bid_price+y.best_ask_price)/2
    y["spread_bp"] = (y.best_ask_price-y.best_bid_price)*10000/y.mid
    y["buy_cost_bp"] = (y.best_ask_price-y.mid)*10000/y.mid
    y["sell_cost_bp"] = (y.mid-y.best_bid_price)*10000/y.mid
    return y, int((~valid).sum())
