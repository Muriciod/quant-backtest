"""Recuento independiente a partir de velas oficiales, Footprints y series exportadas."""
import argparse
from datetime import timedelta
from decimal import Decimal
import json
from pathlib import Path

import numpy as np
import pandas as pd

from quant_backtest.data import Candle
from quant_backtest.order_flow import measure
from research.micro_data_0140 import PRIORITY, DATES, archive, digest
from research.verify_0120 import replica


def check(x,y,name):
    if len(x)!=len(y) or not np.allclose(x,y,rtol=2e-11,atol=1e-6,equal_nan=True):
        raise ValueError(name)


def check_levels(x,f):
    v = x.buy+x.sell
    if x.duplicated(["minute","price"]).any():
        raise ValueError("nivel duplicado")
    check(x.delta,x.buy-x.sell,"delta por nivel")
    check(x.share,v/v.groupby(x.minute).transform("sum"),"participación")
    group = x.assign(volume=v,quote=x.price*v).groupby("minute")
    for c in ("volume","quote","buy","sell","delta"):
        check(group[c].sum(),f[c],c)
    maximum = v.groupby(x.minute).transform("max")
    expected = x[v==maximum].groupby("minute").price.min()
    check(expected,f.poc,"precio POC")
    check(x[x.poc].price,expected,"POC único")


def partitions(file):
    # Retener como máximo una serie de símbolo, día e intervalo más un bloque.
    remaining = pd.DataFrame()
    for chunk in pd.read_csv(file,chunksize=50000):
        x = pd.concat([remaining,chunk],ignore_index=True)
        last = x.iloc[-1]
        tail = (x.symbol==last.symbol)&(x.day==last.day)&(x.width==last.width)
        yield from x[~tail].groupby(["symbol","day","width"],sort=False)
        remaining = x[tail]
    yield from remaining.groupby(["symbol","day","width"],sort=False)


def verify(path):
    audit = json.loads((path/"audit.json").read_bytes())
    for name, sha in audit["code"].items():
        if digest(Path(name))!=sha:
            raise ValueError(name)
    f = pd.read_csv(path/"features.csv")
    if len(f)!=18240 or f.time.max()>=1735689600000:
        raise ValueError("calendario")
    by = f.groupby(["symbol","day","width"])
    seen = set()
    levels = 0
    for key,x in partitions(path/"footprint.csv.gz"):
        if key in seen:
            raise ValueError("partición repetida")
        seen.add(key)
        symbol,day,w = key
        rows = by.get_group(key)
        start = pd.Timestamp(day,tz="UTC")
        minute = np.arange(0,1440,w)
        if (not np.array_equal(rows.minute,minute) or
                not np.array_equal(rows.time,(minute+w)*60000+int(start.timestamp()*1000))):
            raise ValueError("cierres")
        check_levels(x,rows)
        levels += len(x)
        orig = pd.read_csv(archive(symbol,day,"1m"))
        g = orig.groupby(orig.index//w)
        for col,method in (("open","first"),("high","max"),("low","min"),("close","last")):
            check(rows[col],g[col].agg(method),col)
        check(rows.trades,g["count"].sum(),"operaciones")
        buy = g.taker_buy_volume.sum()
        volume = g.volume.sum()
        check(rows.volume,volume,"volumen")
        check(rows.buy,buy,"agresor")
        check(rows.cvd,(2*buy-volume).cumsum(),"CVD")
        check(rows.vwap,g.quote_volume.sum().cumsum()/volume.cumsum(),"VWAP")
        if w==15:
            candles = [Candle(start.to_pydatetime()+timedelta(minutes=int(row.minute)),
                       *(Decimal(str(z)) for z in (row.open,row.high,row.low,row.close,row.volume)),
                       taker_buy_base_asset_volume=Decimal(str(row.buy))) for row in rows.itertuples()]
            check(rows.cvd,[float(z.cvd) for z in measure(candles,20)],"CVD de 0.5.0")
        oi = pd.read_csv(archive(symbol,day,"metrics"))
        index = (minute+w)//5-1
        check(rows.oi,oi.sum_open_interest.reindex(index),"OI causal")
    if seen!={(s,d,w) for s in PRIORITY for d in DATES for w in (1,5,15)} or levels!=audit["levels"]:
        raise ValueError("particiones faltantes")
    y = pd.read_csv(path/"quotes.csv")
    if (y.duplicated(["symbol","time"]).any() or not (y.transaction_time>y.time).all()
            or not (y.event_time>=y.transaction_time).all() or (y.event_time-y.time>2000).any()
            or (y.best_bid_price>=y.best_ask_price).any()):
        raise ValueError("punta inválida")
    check(y.buy_cost_bp+y.sell_cost_bp, y.spread_bp,"costo de cruce")
    return dict(minutes=len(f[f.width==1]),frames=len(f),levels=levels,quotes=len(y))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first",type=Path)
    parser.add_argument("second",type=Path,nargs="?")
    args = parser.parse_args()
    report = verify(args.first)
    if args.second:
        report["identical_files"] = replica(args.first,args.second)
    print(report)
