"""Evaluación descriptiva posterior al cierre del preflight de OFA-01."""
import argparse
from decimal import Decimal as D
import json
from pathlib import Path

import pandas as pd

from quant_backtest.binance_vision import staging_directory
from quant_backtest.regimes import classify
from quant_backtest.reporting import _write_json
from research import ofa_data_0150 as src
from research.costs_0150 import pick, evaluate
from research.micro_data_0140 import blocks,digest
from research.ofa_0150 import stamp
from research.pilot_0140 import FUNDING, HEADERS
from research.preflight_0150 import midnight
from research.report_0120 import table


def earliest(chunks,start,latency):
    """Primer evento por frontera aun si las filas de dos tramos están intercaladas."""
    keep = []
    if type(latency)!=int or not 0<=latency<2000:
        raise ValueError("latencia en ms inválida")
    for x in chunks:
        t,e = x.transaction_time,x.event_time
        boundary = t//60000*60000
        valid = ((t>boundary+latency)&(e>=t)&(e<=boundary+2000)&
                 (boundary>=start)&(e<start+86400000))
        z = x[valid].copy()
        z["target"] = boundary[valid]
        keep.append(z.sort_values(["event_time","update_id"]).drop_duplicates("target"))
    y = pd.concat(keep).sort_values(["event_time","update_id"])
    if y.duplicated("update_id").any():
        raise ValueError("actualizaciones repetidas")
    return {int(r["target"]):r for r in y.drop_duplicates("target").to_dict("records")}


def market():
    if digest(FUNDING)!="ea15199078c1c017bbf64fceb5e129d26ebcf2293968f861df677b61fa42befc":
        raise ValueError("panel alterado")
    x = pd.read_csv(FUNDING,dtype=str)
    btc = x[(x.symbol=="BTCUSDT") & (x.time.str[11:13]=="23") & (x.time.str[:10]<=src.DAYS[-1])]
    regimes = dict(zip(btc.time.str[:10],classify([D(v) for v in btc.perp_close]),strict=True))
    return x[x.paid_at.notna()],regimes


def run(pre,out,latency=0):
    if out.exists():
        raise FileExistsError(out)
    meta = json.loads((pre/"preflight.json").read_bytes())
    if (meta["outcomes"] or meta["signal_hash"]!=digest(pre/"signals.json")
            or any(meta[k]!=v for k,v in src.registration().items())):
        raise ValueError("preflight no verificable")
    events = json.loads((pre/"signals.json").read_bytes())
    files = src.inventory("quotes",events)
    funding,regimes = market()
    books,coverage,records,quotes = {},[],[],[]
    for s,d,k in src.plan("quotes",events):
        start = midnight(d)
        book = earliest(blocks(src.archive(s,d,k),HEADERS[k]),start,latency)
        books[s,d] = book
        valid = sum(t>start and 0<r["best_bid_price"]<r["best_ask_price"] and
                    min(r["best_bid_qty"],r["best_ask_qty"])>0 for t,r in book.items())
        coverage.append(dict(symbol=s,day=d,valid=valid,total=1440,share=valid/1440))
    for event in events:
        if event["status"] not in ("unmatched","paired"):
            continue
        for role in ("event","control"):
            r = event.copy()
            if role=="control":
                if not r["control_day"]:
                    continue
                r.update(day=r["control_day"],minute=r["control_minute"])
            s,d = r["symbol"],r["day"]
            t = int(stamp(r).timestamp()*1000)
            book = books[s,d]
            key = dict(symbol=s,day=d,side=r["side"],role=role,minute=r["minute"],
                       signal=stamp(r).isoformat(),event_signal=event["signal"])
            for when in (t,t+1800000):
                if when in book:
                    quotes.append(key|book[when])
            f = funding[(funding.symbol==s)&funding.time.str.startswith(d)]
            flows = [(pd.Timestamp(p.paid_at).value//1000000,p.rate,p.payment_mark)
                     for p in f.itertuples()]
            result = evaluate(r["side"],book.get(t),book.get(t+1800000),flows)
            records.append(key|dict(trend=regimes[d][0],volatility=regimes[d][1])|result)
    with staging_directory(out) as folder:
        for name,rows in [("inventory",files),("quotes",quotes),("coverage",coverage),("returns",records)]:
            table(folder,name,pd.DataFrame(rows))
        assets = pd.read_csv(pre/"assets.csv")
        summary = []
        for a in assets.itertuples():
            matching = [r for r in records if r["symbol"]==a.symbol and r["side"]==a.side
                        and r["role"]=="event" and r["status"]=="ok"]
            def mean(k):
                return sum(r[k] for r in matching)/len(matching) if matching else None
            summary.append(dict(symbol=a.symbol,side=a.side,signals=a.signal,pairs=a.paired,
                priced=len(matching),positive_share=mean("favorable"),gross_bp=mean("gross_bp"),
                net_bp=mean("net_bp"),stress_bp=mean("stress_bp")))
        table(folder,"summary",pd.DataFrame(summary))
        if any(v["pairs"]>=100 for v in meta["sample"].values()):
            raise ValueError("el piloto descriptivo no implementa inferencia confirmatoria")
        _write_json(folder/"decision.json",dict(version="0.15.0",latency_ms=latency,
            classification="evidencia insuficiente",preflight=digest(pre/"preflight.json"),
            formal_inference=False,paired_excess_bp=None,priced=sum(r["status"]=="ok" for r in records),
            **src.registration()))


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pre",type=Path)
    parser.add_argument("out",type=Path)
    parser.add_argument("--latency-ms",type=int,default=0)
    args = parser.parse_args()
    run(args.pre,args.out,args.latency_ms)
