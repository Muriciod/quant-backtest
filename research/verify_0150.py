"""Contraste independiente del recuento y las referencias publicadas de OFA-01."""
from decimal import Decimal as D
import json
from pathlib import Path

import numpy as np
import pandas as pd

from research import ofa_data_0150 as src
from research.micro_data_0140 import blocks, digest
from research.pilot_0140 import HEADERS
from research.preflight_0150 import minutes, midnight
from research.verify_0120 import replica

PRE = Path("results/ofa-preflight-0.15.0")
OUT = Path("results/ofa-0.15.0")


def check_tail(x,r):
    price = (x.price*100000).round().astype("int64")
    lo,hi = [int(D(r[k])*100000) for k in ("low","high")]
    long = r["side"]=="long"
    tail = 4*price<=3*lo+hi if long else 4*price>=3*hi+lo
    qty = (x.qty*10000).round().astype("int64")
    buy = int(qty[tail & ~x.is_buyer_maker].sum())
    sell = int(qty[tail & x.is_buyer_maker].sum())
    ok = buy+sell>0 and (sell>=3*buy if long else buy>=3*sell)
    if (buy!=D(r["quarter_buy"])*10000 or sell!=D(r["quarter_sell"])*10000 or ok!=r["extreme"]):
        raise ValueError("diferencia en el cuarto extremo")
    return ok


def recount(frame):
    def matrix(k,scale=100000):
        return np.rint(frame[k].to_numpy()*scale).astype("int64").reshape(-1,5)
    o,c = matrix("open")[:,0],matrix("close")[:,-1]
    h,l = matrix("high").max(axis=1),matrix("low").min(axis=1)
    v,b = matrix("volume",10000).sum(axis=1),matrix("buy",10000).sum(axis=1)
    for side,sign,edges in [("long",1,l),("short",-1,-h)]:
        level = None
        for i,edge in enumerate(edges):
            if i>=20:
                prior = slice(i-20,i)
                total = (h[prior]-l[prior]).sum()
                high_volume = v[i]*40>=3*v[prior].sum()
                near = level is not None and abs(edge-level)*2000<=abs(level)
                if total>0 and high_volume and (o[i]-c[i])*sign*80<=total:
                    delta = 2*b[i]-v[i]
                    if -sign*delta*5>=2*v[i] or (near and abs(delta)*10<=v[i]):
                        role = "neutral" if abs(delta)*10<=v[i] else "pressure"
                        confirmed = None
                        if near and i+1<len(c):
                            confirmed = sign*c[i+1]>max(level,sign*h[i],sign*l[i])
                        yield i*5,side,role,near,confirmed
            if level is not None and sign*c[i]<level:
                level = None
            if i>=4 and edges[i-2]<min(edges[i-4],edges[i-3],edges[i-1],edge):
                level = edges[i-2]


def original(s,d,kind):
    return blocks(src.archive(s,d,kind),HEADERS[kind])


def verify():
    src.registration()
    for path in (PRE,OUT):
        other = Path(str(path).replace("-0.15.","-replica-0.15."))
        print(path,replica(path,other))
    files = pd.concat([pd.read_csv(p) for p in
                       (PRE/"inventory.csv",PRE/"detail_inventory.csv",OUT/"inventory.csv")])
    for r in files.itertuples():
        path = (next(p for p,url in src.rest(r.symbol,r.date) if url==r.url)
                if r.kind=="rest" else src.archive(r.symbol,r.date,r.kind))
        if digest(path)!=r.sha256:
            raise ValueError(path)
    print("Fuentes",files.url.nunique())
    rows = json.loads((PRE/"selection.json").read_bytes())
    expected = {(r["symbol"],r["day"],r["minute"],r["side"],r["role"],
                 r["near"],r["confirmed"]) for r in rows}
    actual = {(s,d,*x) for s in src.PRIORITY for month in src.MONTHS
              for d,frame in minutes(s,month) if (s,d)!=("BTCUSDT","2023-11-10")
              for x in recount(frame)}
    if actual!=expected or len(actual)!=len(rows):
        raise ValueError("diferencia en selección")
    candidates = []
    for r in rows:
        if r["role"]!="pressure" or not r["near"]:
            continue
        start = midnight(r["day"])+r["minute"]*60000
        tape = pd.concat([x[x.time.between(start,start+299999)]
                          for x in original(r["symbol"],r["day"],"trades")])
        if check_tail(tape,r):
            candidates.append(r)
    signals = [r for r in candidates if r["confirmed"]]
    print("Selección, candidatas, señales",len(actual),len(candidates),len(signals))
    event, = signals
    s,d = event["symbol"],event["day"]
    def time(r):
        return midnight(r["day"])+(r["minute"]+10)*60000
    t = time(event)
    controls = [r for r in rows if r["role"]=="neutral" and r["confirmed"] and
                r["symbol"]==s and r["side"]==event["side"] and
                r["minute"]+40<1440 and 2402000<t-time(r)<=28*86400000 and
                time(r)//21600000%4==t//21600000%4]
    if controls or event["side"]!="long":
        raise ValueError("cambió la muestra sin control")
    quotes = pd.read_csv(OUT/"quotes.csv")
    first = {}
    for x in original(s,d,"bookTicker"):
        for goal in (t,t+1800000):
            subset = x[(x.transaction_time>goal)&(x.transaction_time<=x.event_time)&
                       (x.event_time<=goal+2000)]
            for q in subset.itertuples():
                if goal not in first or (q.event_time,q.update_id)<(first[goal].event_time,first[goal].update_id):
                    first[goal] = q
    for q in quotes.itertuples():
        if any(getattr(q,k)!=getattr(first[q.target],k) for k in HEADERS["bookTicker"].split(",")):
            raise ValueError("la punta publicada no es la primera")
    entry = D(str(first[t].best_ask_price))
    exit_price = D(str(first[t+1800000].best_bid_price))
    net = (exit_price*9995-entry*10005)/entry
    result, = pd.read_csv(OUT/"returns.csv",dtype=str).itertuples()
    if len(quotes)!=2 or abs(net-D(result.net_bp))>D("1e-20"):
        raise ValueError("diferencia en el resultado económico")
    print("Pares",len(controls),"neto en pb",net)


if __name__=="__main__":
    verify()
