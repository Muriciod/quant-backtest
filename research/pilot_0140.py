"""Piloto técnico de flujo USDⓈ-M. Sin medición de retornos posteriores."""
import argparse
from gzip import GzipFile
from io import TextIOWrapper
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from quant_backtest import microstructure as m
from quant_backtest.binance_vision import staging_directory
from quant_backtest.reporting import _write_json
from research.micro_data_0140 import DATES, PRIORITY, archive, blocks, digest, inventory, PROTOCOL
from research.report_0120 import table

HEADERS = {
    "trades": "id,price,qty,quote_qty,time,is_buyer_maker",
    "aggTrades": "agg_trade_id,price,quantity,first_trade_id,last_trade_id,transact_time,is_buyer_maker",
    "bookTicker": "update_id,best_bid_price,best_bid_qty,best_ask_price,best_ask_qty,transaction_time,event_time",
    "bookDepth": "timestamp,percentage,depth,notional",
    "metrics": "create_time,symbol,sum_open_interest,sum_open_interest_value,count_toptrader_long_short_ratio,"
               "sum_toptrader_long_short_ratio,count_long_short_ratio,sum_taker_long_short_vol_ratio",
    "1m": "open_time,open,high,low,close,volume,close_time,quote_volume,count,taker_buy_volume,"
          "taker_buy_quote_volume,ignore",
}
FUNDING = Path("results/carry-0.13.0/market.csv.gz")


def read(s, day, kind):
    return blocks(archive(s,day,kind), HEADERS[kind])


def gaps(ids, last):
    values = ids.to_numpy()
    if values.dtype.kind not in "iu" or (np.diff(values)<=0).any() or last is not None and values[0]<=last:
        raise ValueError("ID duplicado o decreciente")
    return int(values[-1]-(values[0]-1 if last is None else last)-len(values))


def trades(s, day, start, kind):
    parts = []
    last_id = last_time = None
    skipped = rows = 0
    for x in read(s,day,kind):
        if kind=="aggTrades":
            x = x.rename(columns=dict(agg_trade_id="id", transact_time="time", quantity="qty"))
            if (x.last_trade_id<x.first_trade_id).any():
                raise ValueError("rango invertido de operaciones")
        elif not np.allclose(x.price*x.qty,x.quote_qty,atol=1e-7,rtol=0):
            raise ValueError("nominal de operación")
        skipped += gaps(x.id,last_id)
        if last_time is not None and x.time.iloc[0]<last_time:
            raise ValueError("bloques invertidos")
        last_id, last_time = x.id.iloc[-1], x.time.iloc[-1]
        rows += len(x)
        parts.append(m.reduce_prints(x,start))
    bars, levels = m.combine(parts)
    return bars, levels, dict(rows=rows, skipped_ids=skipped)


def originals(s, day, start):
    z, = read(s,day,"1m")
    expected = start+np.arange(1440)*m.MINUTE
    if not (np.array_equal(z.open_time,expected) and np.array_equal(z.close_time,expected+59999)):
        raise ValueError("calendario de velas incompleto")
    return z.rename(columns={"taker_buy_volume":"buy","quote_volume":"quote",
        "taker_buy_quote_volume":"buy_quote","count":"trades"})[list(m.OHLCV)]


def interest(s, day, start, bars):
    z, = read(s,day,"metrics")
    stamps = start+np.arange(288)*300000
    if (not (z.symbol==s).all() or (z.sum_open_interest_value<=0).any()
            or not pd.DatetimeIndex(pd.to_datetime(z.create_time,utc=True)).equals(
                pd.to_datetime(stamps,unit="ms",utc=True))):
        raise ValueError("serie de interés abierto inválida")
    prices = bars.close.shift().iloc[::5].to_numpy()
    return m.interest(stamps,z.sum_open_interest,prices)


def depth(s, day):
    x, = read(s,day,"bookDepth")
    times = pd.to_datetime(x.timestamp,utc=True)
    if (not times.is_monotonic_increasing or not x.timestamp.str.startswith(day+" ").all()
            or (x[["notional","depth"]] < 0).any().any()):
        raise ValueError("profundidad inválida")
    grid = x.pivot(index="timestamp",columns="percentage",values="depth")
    if list(grid)!=[-5,-4,-3,-2,-1,1,2,3,4,5] or grid.isna().any().any():
        raise ValueError("bandas incompletas")
    return dict(snapshots=len(grid),first=grid.index[0],last=grid.index[-1],
                median_minus1=grid[-1].median(),median_plus1=grid[1].median())


def quote_runs(blocks):
    """Dos ZIP alternan dos secuencias de IDs disjuntas desde la primera fila."""
    last = {}
    split = cutoff = None
    for x in blocks:
        if not last and len(x)>=3 and x.update_id.iloc[0]<x.update_id.iloc[2]<x.update_id.iloc[1]:
            split = x.update_id.iloc[1]
            cutoff = x.event_time.iloc[1]
        lanes = (x,) if split is None else (x[x.update_id<split],x[x.update_id>=split])
        for i, lane in enumerate(lanes):
            if lane.empty:
                continue
            prev_id, prev_time = last.get(i,(None,0))
            gaps(lane.update_id,prev_id)
            if (not lane.event_time.is_monotonic_increasing or lane.event_time.iloc[0]<prev_time
                    or split is not None and i==0 and lane.event_time.iloc[-1]>cutoff):
                raise ValueError("secuencias de puntas no verificables")
            last[i] = lane.update_id.iloc[-1],lane.event_time.iloc[-1]
            yield lane


def quotes(s, day, start):
    rows = bad = reversals = 0
    chunks = []
    def records():
        nonlocal reversals
        last_time = 0
        for x in read(s,day,"bookTicker"):
            times = x.event_time.to_numpy()
            reversals += int((np.diff(times)<0).sum()) + int(times[0]<last_time)
            last_time = times[-1]
            yield x
    for x in quote_runs(records()):
        out, invalid = m.post_quotes(x,start)
        rows += len(x)
        bad += invalid
        chunks.append(out)
    y = pd.concat(chunks).sort_values(["event_time","update_id"]).drop_duplicates("time")
    y = y[y.time>start].sort_values("time").copy()
    y["hour"] = (y.time-start)//3600000
    y["delay_ms"] = y.event_time-y.time
    y["buy_100"] = y.best_ask_qty*y.best_ask_price>=100
    y["sell_100"] = y.best_bid_qty*y.best_bid_price>=100
    return y,dict(status="sampled",rows=rows,invalid=bad,reversals=reversals,matched=len(y),
                  boundaries=1440,coverage=len(y)/1440)


def align_quotes(bars, quotes):
    return bars.merge(quotes[["time","spread_bp","delay_ms"]],how="left",on="time",
                      validate="1:1").rename(columns={"spread_bp":"post_spread_bp"})


def distribution(y, bars):
    x = y.merge(bars,on="time",validate="1:1")
    for hour,g in [("all",x),*x.groupby("hour")]:
        def rho(col):
            return (g.spread_bp.rank().corr(g[col].rank()) if len(g)>2 and
                    g.spread_bp.nunique()>1 and g[col].nunique()>1 else None)
        yield dict(hour=hour, n=len(g), median_bp=g.spread_bp.median(), p95_bp=g.spread_bp.quantile(.95),
                   p99_bp=g.spread_bp.quantile(.99), median_delay=g.delay_ms.median(),
                   visible_both=int((g.buy_100 & g.sell_100).sum()),
                   rho_range=rho("range_bp"),rho_volume=rho("volume"))


def funding():
    if digest(FUNDING)!="ea15199078c1c017bbf64fceb5e129d26ebcf2293968f861df677b61fa42befc":
        raise ValueError("panel de financiación modificado")
    f = pd.read_csv(FUNDING,usecols=["symbol","time","paid_at","rate","payment_mark"])
    f = f[f.time.str[:10].isin(DATES) & f.paid_at.notna()].copy()
    f["day"] = f.time.str[:10]
    delay = pd.to_datetime(f.paid_at,utc=True,format="ISO8601")-pd.to_datetime(f.time,utc=True)
    if (not delay.dt.total_seconds().between(0,1).all() or f.isna().any().any()
            or f.duplicated(["symbol","time"]).any() or len(f)!=30
            or not f.groupby(["symbol","day"]).size().eq(3).all()):
        raise ValueError("funding incompleto")
    return f


def run(output):
    if output.exists():
        raise FileExistsError(output)
    files = inventory()
    audits, stats, features, books, samples, bands = [], [], [], [], [], []
    nlevels = 0
    with staging_directory(output) as folder:
        table(folder,"inventory",pd.DataFrame(files))
        table(folder,"funding",funding())
        with ((folder/"footprint.csv.gz").open("wb") as target,
              GzipFile(filename="",mode="wb",fileobj=target,
                       mtime=0,compresslevel=2) as gz,
              TextIOWrapper(gz,encoding="utf8",newline="") as stream):
            for day in DATES:
                start = int(pd.Timestamp(day,tz="UTC").timestamp()*1000)
                for s in PRIORITY:
                    print(day,s,flush=True)
                    key = dict(symbol=s,day=day)
                    original = originals(s,day,start)
                    for kind in ("aggTrades","trades"):
                        bars, levels, counts = trades(s,day,start,kind)
                        errors = m.reconcile(bars,original,strict=kind=="trades")
                        if kind=="aggTrades":
                            # Un agregado contiene múltiples operaciones. Su recuento no es equiparable.
                            errors.pop("trades")
                        audits.append(dict(**key,kind=kind,**counts,**errors,
                            volume_difference=round(bars.volume.sum()-original.volume.sum(),8)))
                        if kind=="aggTrades":
                            del levels
                    oi = interest(s,day,start,bars)
                    samples.append(oi.assign(**key))
                    bands.append(dict(**key,**depth(s,day)))
                    y,quality = quotes(s,day,start)
                    books.append(y.assign(**key))
                    for row in distribution(y,bars.assign(time=start+(bars.index+1)*m.MINUTE,
                                                range_bp=(bars.high-bars.low)/bars.open*10000)):
                        stats.append(dict(**key,**quality,**row))
                    for width in (1,5,15):
                        fp = m.footprint(levels,width)
                        f = m.features(bars,fp,start,width)
                        for col in ("buy","sell","delta"):
                            if not np.allclose(fp.groupby("minute")[col].sum(),f[col],rtol=0,atol=1e-7):
                                raise ValueError(f"descuadre de {col}")
                        merged = m.asof(f.time,oi)
                        f = align_quotes(f.reset_index(),y)
                        features.append(pd.concat([f,merged.drop(columns="time")],axis=1).assign(**key,width=width))
                        fp.assign(**key,width=width).to_csv(stream,index=False,header=nlevels==0,
                                            float_format="%.12g",lineterminator="\n")
                        nlevels += len(fp)
        frames = pd.concat(features,ignore_index=True)
        for name, frame in [("features",frames), ("quotes",pd.concat(books,ignore_index=True)),
                            ("oi",pd.concat(samples,ignore_index=True)), ("depth",pd.DataFrame(bands)),
                            ("spread",pd.DataFrame(stats)), ("reconciliation",pd.DataFrame(audits))]:
            table(folder,name,frame)
        code = ["src/quant_backtest/microstructure.py","src/quant_backtest/context.py",
                "src/quant_backtest/order_flow.py","research/verify_0140.py",
                "research/micro_data_0140.py","research/pilot_0140.py","research/report_0120.py"]
        _write_json(folder/"audit.json",dict(version="0.14.0",protocol=PROTOCOL,
            code={name:digest(Path(name)) for name in code},funding=digest(FUNDING),
            dates=DATES,symbols=PRIORITY,coverage_days=len(DATES),required_days=60,
            hypothesis="OFA-01",decision="pilot_only",events_evaluated=False,
            features=len(frames),levels=nlevels,quotes=sum(map(len,books)),pandas=pd.__version__,
            numpy=np.__version__,zip_bytes=sum(x["zip_bytes"] for x in files),
            csv_bytes=sum(x["csv_bytes"] for x in files)))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    start = perf_counter()
    run(parser.parse_args().output)
    print(f"{perf_counter()-start:.1f} s")

