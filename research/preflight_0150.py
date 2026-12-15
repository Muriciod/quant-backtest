"""OFA-01. Fase sin resultados posteriores. Los archivos de puntas siguen cerrados."""
import argparse
from collections import Counter
import json
from pathlib import Path
import numpy as np
import pandas as pd

from quant_backtest import microstructure as m
from quant_backtest.binance_vision import staging_directory
from quant_backtest.reporting import _write_json
from research import ofa_data_0150 as src
from research.micro_data_0140 import blocks, digest
from research.pilot_0140 import HEADERS, gaps, FUNDING
from research.ofa_0150 import scan, match, quarter, SIDES
from research.report_0120 import table

FIELDS = dict(taker_buy_volume="buy",quote_volume="quote",
              taker_buy_quote_volume="buy_quote",count="trades")


def midnight(day):
    return int(pd.Timestamp(day,tz="UTC").timestamp())*1000


def minutes(s,month):
    x, = blocks(src.archive(s,month,"1m"),HEADERS["1m"])
    days = [d for d in src.DAYS if d.startswith(month)]
    clock = midnight(days[0])+np.arange(len(days)*1440)*m.MINUTE
    if not np.array_equal(x.open_time,clock) or not np.array_equal(x.close_time,clock+59999):
        raise ValueError(f"reloj mensual {s} {month}")
    for i,d in enumerate(days):
        raw = x.iloc[i*1440:(i+1)*1440].reset_index(drop=True)
        if src.REPAIRS[s]==d:
            y = [r for p,_ in src.rest(s,d) for r in json.loads(p.read_bytes())]
            api = pd.DataFrame(y,columns=x.columns).apply(pd.to_numeric)
            for c in ("open_time","close_time"):
                if not api[c].equals(raw[c]):
                    raise ValueError("REST desalineado")
            raw = api
        if (raw.volume<=0).any() or not raw.taker_buy_volume.between(0,raw.volume).all():
            raise ValueError(f"volumen inválido {s} {d}")
        bars = raw.rename(columns=FIELDS)[list(m.OHLCV)]
        yield d,bars


def nominal_check(bars,original,api):
    m.reconcile(bars,original)
    m.reconcile(bars,api)


def individual(s,d,original,strict=True):
    parts = []
    anomalies = []
    last_id = last_time = None
    skipped = rows = 0
    for x in blocks(src.archive(s,d,"trades"),HEADERS["trades"]):
        skipped += gaps(x.id,last_id)
        anomalies.extend(x.loc[(x.price*x.qty-x.quote_qty).abs()>1e-7,"id"].tolist())
        if last_time is not None and x.time.iloc[0]<last_time:
            raise ValueError(f"secuencia {s} {d}")
        last_id,last_time = x.id.iloc[-1],x.time.iloc[-1]
        rows += len(x)
        parts.append(m.reduce_prints(x,midnight(d)))
    bars, levels = m.combine(parts)
    errors = m.reconcile(bars,original,strict=strict)
    if anomalies:
        y = [r for p,_ in src.rest(s,d) for r in json.loads(p.read_bytes())]
        api = pd.DataFrame(y,columns=HEADERS["1m"].split(",")).apply(pd.to_numeric)
        clock = midnight(d)+np.arange(1440)*m.MINUTE
        if not np.array_equal(api.open_time,clock) or not np.array_equal(api.close_time,clock+59999):
            raise ValueError("reloj REST")
        nominal_check(bars,original,api.rename(columns=FIELDS))
    return levels,dict(symbol=s,day=d,rows=rows,skipped_ids=skipped,
                       bad_quote_ids=" ".join(map(str,anomalies)),**errors)


def funding_and_hourly():
    if digest(FUNDING)!="ea15199078c1c017bbf64fceb5e129d26ebcf2293968f861df677b61fa42befc":
        raise ValueError("fuente horaria alterada")
    x = pd.read_csv(FUNDING)
    x["day"] = x.time.str[:10]
    x = x[x.day.isin(src.DAYS)]
    f = x[x.paid_at.notna()]
    if (len(f)!=1380 or not f.groupby(["symbol","day"]).size().eq(3).all()
            or f[["rate","payment_mark"]].isna().any().any()):
        raise ValueError("funding incompleto")
    return x.groupby(["symbol","day"])


def screen(folder):
    originals = src.inventory("minutes",[])+src.inventory("repair",[])
    source = funding_and_hourly()
    records, stats, repairs = [], [], []
    for s in src.PRIORITY:
        for month in src.MONTHS:
            for day,bars in minutes(s,month):
                if src.REPAIRS[s]==day:
                    _,receipt = individual(s,day,bars,strict=False)
                    receipt["accepted"] = not any(receipt[c] for c in m.OHLCV)
                    repairs.append(receipt)
                    if not receipt["accepted"]:
                        stats.extend(dict(symbol=s,day=day,side=k,excluded=True) for k in SIDES)
                        continue
                hourly = source.get_group((s,day))
                if not np.allclose(bars.volume.to_numpy().reshape(24,60).sum(axis=1),
                                   hourly.perp_volume,rtol=0,atol=1e-6):
                    raise ValueError(f"volumen horario {s} {day}")
                f = bars.groupby(bars.index//5).agg(m.OHLCV)
                f[["volume","buy"]] = f[["volume","buy"]].round(4)
                selected,counts = scan(s,day,f)
                records.extend(selected)
                stats.extend(dict(r,excluded=False) for r in counts)
        print(s,flush=True)
    detail = [r for r in records if r["role"]=="pressure"]
    _write_json(folder/"contacts.json",records)
    _write_json(folder/"detail.json",detail)
    table(folder,"repairs",pd.DataFrame(repairs))
    table(folder,"daily",pd.DataFrame(stats))
    table(folder,"inventory",pd.DataFrame(originals))
    plan = src.plan("detail",detail)
    print(Counter((r["role"],r["near"],r["confirmed"]) for r in records))
    print("detalle",len(plan),sum(src.catalog()[item] for item in plan))


def interest(stamps,values,prices):
    x = pd.DataFrame(dict(oi_time=stamps,raw=values.to_numpy(),p=np.asarray(prices)))
    valid = x.raw.gt(0) & np.isfinite(x.raw)
    runs = [m.interest(g.oi_time.to_numpy(),g.raw,g.p.to_numpy())
            for _,g in x[valid].groupby((~valid).cumsum())]
    out = x[["oi_time"]].merge(pd.concat(runs),on="oi_time",how="left")
    out["available"] = out.oi_time+300000
    return out


def details(folder,records):
    pressures = [r for r in records if r["role"]=="pressure"]
    files = src.inventory("detail",pressures)
    receipts,frames,prints = [],[],[]
    def audit(request):
        for s,day,k in src.plan("detail",request):
            if k!="trades" or any(r["symbol"]==s and r["day"]==day for r in receipts):
                continue
            print(s,day,flush=True)
            bars = next(x for d,x in minutes(s,day[:7]) if d==day)
            levels,receipt = individual(s,day,bars)
            receipts.append(receipt)
            fp = m.footprint(levels,5)
            f = m.features(bars,fp,midnight(day),5).reset_index()
            if (s,day,"metrics") in src.catalog():
                z = pd.read_csv(src.archive(s,day,"metrics"))
                if ",".join(z.columns)!=HEADERS["metrics"]:
                    raise ValueError("cabecera de OI")
                z = z.sort_values("create_time")
                stamps = midnight(day)+np.arange(288)*300000
                if (not (z.symbol==s).all() or not pd.DatetimeIndex(pd.to_datetime(
                        z.create_time,utc=True)).equals(pd.to_datetime(stamps,unit="ms",utc=True))):
                    raise ValueError("reloj de interés abierto")
                oi = interest(stamps,z.sum_open_interest,bars.close.shift().iloc[::5].to_numpy())
                receipt["missing_oi"] = int(oi.oi.isna().sum())
                f = f.merge(m.asof(f.time,oi),on="time",validate="1:1")
            frames.append(f.assign(symbol=s,day=day))
            selected = set()
            for r in records:
                if (r["symbol"],r["day"])!=(s,day):
                    continue
                t = r["minute"]
                if r["role"]=="pressure":
                    buy,sell,ok = quarter(fp[fp.minute==t],r["low"],r["high"],r["side"])
                    r.update(quarter_buy=str(buy),quarter_sell=str(sell),extreme=ok)
                if r["role"]=="pressure" or r["confirmed"]:
                    selected.update(range(t-10,t+45,5))
            prints.append(fp[fp.minute.isin(selected)].assign(symbol=s,day=day))
    audit(pressures)
    events = match(records)
    controls = [e for e in events if e["status"]=="paired"]
    if controls:
        files = src.inventory("detail",pressures+controls)
        audit(controls)
    _write_json(folder/"signals.json",events)
    _write_json(folder/"selection.json",records)
    files.extend(x for x in src.inventory("nominal",[]) if x["kind"]=="rest")
    table(folder,"detail_inventory",pd.DataFrame(files))
    table(folder,"individual",pd.DataFrame(receipts))
    table(folder,"features",pd.concat(frames,ignore_index=True))
    pd.concat(prints,ignore_index=True).to_csv(folder/"levels.csv.gz",index=False,float_format="%.12g",
            lineterminator="\n",compression=dict(method="gzip",mtime=0))
    summarize(folder,records,events)


def summarize(folder,records,events):
    daily = pd.read_csv(folder/"daily.csv").fillna(0)
    columns = ["pressure","near","candidate","signal","neutral","confirmed_control",
               "overlap","censored","unmatched","paired"]
    counts = []
    for d in daily.to_dict("records"):
        def same(r):
            return all(d[k]==r[k] for k in ("symbol","day","side"))
        contacts = [r for r in records if same(r)]
        p = [r for r in contacts if r["role"]=="pressure"]
        n = [r for r in contacts if r["role"]=="neutral"]
        e = [r for r in events if same(r)]
        count = Counter(r["status"] for r in e)
        counts.append(dict(**d,pressure=len(p),near=sum(r["near"] for r in p),
                           candidate=sum(r["near"] and r["extreme"] for r in p),
                           signal=len(e),neutral=len(n),confirmed_control=sum(
                           bool(r["confirmed"]) for r in n),
                           **{k:count[k] for k in columns[-4:]}))
    df = pd.DataFrame(counts)
    df["month"] = df.day.str[:7]
    table(folder,"counts",df)
    for name,group in (("assets",["symbol","side"]),("months",["month","side"])):
        table(folder,name,df.groupby(group)[columns].sum().reset_index())
    sample = {}
    for side in SIDES:
        data = df[df.side==side]
        sizes = data.groupby("day").paired.sum()
        sample[side] = dict(pairs=int(sizes.sum()),dates=int((sizes>0).sum()),
            effective_dates=float(sizes.sum()**2/(sizes**2).sum()) if sizes.any() else 0.,
            assets=int(data.loc[data.paired>0,"symbol"].nunique()))
    quotes = src.plan("quotes",events)
    _write_json(folder/"preflight.json",dict(**src.registration(),sample=sample,
                signals=len(events),potential_common_days=int(df.groupby("day").excluded.max().eq(False).sum()),
                listed_bbo=sum(k=="bookTicker" for _,_,k in src.catalog()),
                needed=quotes,bytes=sum(src.catalog()[k] for k in quotes),
                signal_hash=digest(folder/"signals.json"),outcomes=False))
    print("signals",events,"sample",sample)


def run(output):
    if output.exists():
        raise FileExistsError(output)
    with staging_directory(output) as folder:
        screen(folder)
        details(folder,json.loads((folder/"contacts.json").read_bytes()))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)

