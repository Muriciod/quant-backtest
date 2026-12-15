"""CAR-01. Experimento de dos patas y resultados sobre capital total."""
import argparse
from decimal import Decimal as D, localcontext
from hashlib import sha256
from math import sqrt
from pathlib import Path
from platform import python_version

import numpy as np
import pandas as pd

from quant_backtest.binance_vision import staging_directory
from quant_backtest.execution import ACCOUNTING_CONTEXT
from quant_backtest.regimes import classify
from quant_backtest.reporting import _write_json
from research import carry_data_0130 as src, pair_0130 as pair, um
from research.report_0120 import compressed, table
from research.um_0120 import PRIORITY, ROOT as RAW
from research.pair_0130 import FIRST, LAST, CAPITAL
from research.charts_0130 import dashboard

DATES=pd.date_range(FIRST,LAST,freq="D")
KEY=["symbol","days","mode"]
STATE="time spot perp mark basis spot_balance spot_cash future_balance reserve committed equity spot_pnl perp_pnl funding costs delta net gross free_margin transfer deficit".split()


def ratios(r):
    annual=r.mean()*sqrt(365)
    sd=r.std(ddof=1) if len(r)>1 else 0.
    down=np.sqrt(np.mean(np.minimum(r,0.)**2))
    return dict(sharpe=annual/sd if sd else None,sortino=annual/down if down else None)


def interval(a,b):
    if not a.index.equals(b.index) or not a.index.equals(DATES[:-1]):
        raise ValueError("calendarios incompatibles")
    monthly=((a+b)/2).resample("MS").agg(["sum","count"])
    idx=np.random.default_rng(1300).integers(len(monthly),size=(10000,len(monthly)))
    boot=monthly["sum"].to_numpy()[idx].sum(axis=1)/monthly["count"].to_numpy()[idx].sum(axis=1)
    return tuple(map(float,np.quantile(boot,[.025,.975])))


def decision(sample,lower):
    if set(sample.symbol)!=set(um.SYMBOLS) or len(sample)!=2:
        return "B"
    if (sample.net<=0).all():
        return "C"
    good=sample[["min_year","without_best","marked_pnl","cost2","half"]].gt(0).all().all()
    if (lower>0 and good and sample.cagr.gt(.03).all() and not sample.breaches.sum()
            and not sample.failed.sum()):
        return "A"
    return "B"


def publish_market(emit,s,data):
    spot,future,marks,index,paid=data
    for t in src.TIMES:
        row=[s,t]
        for bars in (spot,future,marks,index):
            bar=bars[t]
            row.extend([bar.open,bar.high,bar.low,bar.close] if bar else [None]*4)
            if bars is spot or bars is future:
                row.extend([bar.volume,bar.quote_asset_volume,bar.number_of_trades] if bar else [None]*3)
        emit([*row,*paid.get(t,(None,None,None))])
    return dict(symbol=s,hours=len(spot),spot_missing=sum(v is None for v in spot.values()),
                first=src.TIMES[0],last=src.TIMES[-1],
                first_published_mark=next(ts for ts,_,m in paid.values() if m is not None),
                payments=len(paid),missing_marks=sum(v[2] is None for v in paid.values()),
                mark_outside=sum(not marks[t].low<=m<=marks[t].high for t,(_,_,m) in paid.items() if m),
                max_delay_ms=max((ts-t)//um.MS for t,(ts,_,_) in paid.items()),
                median_spot=np.median([float(c.quote_asset_volume) for c in spot.values() if c]),
                median_perp=np.median([float(c.quote_asset_volume) for c in future.values()]))


def simulate(key,data,trace,flow,cycles):
    s,n,mode=key
    balance=peak=CAPITAL
    draw=max_gross=max_committed=max_residual=D(0)
    values={}
    base=mode=="base"
    def snapshot(row):
        nonlocal peak,draw,max_gross,max_committed,max_residual
        t,val=row["time"],row["equity"]
        dd=None
        if val is not None:
            peak=max(peak,val)
            dd=1-val/peak
            draw=max(draw,dd)
            max_gross=max(max_gross,row["gross"])
            max_committed=max(max_committed,row["committed"])
            max_residual=max(max_residual,abs(row["net"]))
            if t.hour==1:
                values.setdefault(t,val)
        elif t.hour==1:
            raise ValueError("falta valoración diaria dentro del ciclo")
        if base:
            trace([*key,start,*(row[k] for k in STATE),dd])

    def payment(r):
        flow([*key,start,*r.values()])

    for start in pair.starts(n):
        values[start]=balance
        result=pair.cycle(start,n,balance,mode,data,snapshot,payment)
        balance=result["end"]
        values[result["exit"]]=balance
        cycles.append(dict(zip(KEY,key))|result)
    # Entre ciclos solo hay efectivo. Cada cierre programado se carga al día que termina.
    series=pd.Series(values).sort_index()
    daily=series.reindex(DATES,method="ffill")
    if daily.iloc[-1]!=balance:
        raise ValueError("saldo final desalineado")
    returns=np.array([float(b/a-1) for a,b in zip(daily,daily.iloc[1:])])
    stats=dict(initial=CAPITAL,final=balance,net=float(balance/CAPITAL-1),
               cagr=float((balance/CAPITAL).sqrt()-1),max_dd=draw,
               vs_opportunity=balance-CAPITAL*D("1.03")**2,max_gross=max_gross,
               max_committed=max_committed,max_residual=max_residual,**ratios(returns))
    return daily,returns,stats


def summarize(stats,items,returns):
    total=items[["received","paid","funding","proxy","fees","slip","spot_pnl","perp_pnl",
                 "lag_pnl","basis_pnl","charges","estimated","after_cost"]].sum()
    closed=items[items.status.isin(["closed","deficit"])]
    observed=closed[closed.estimated==0]
    months=returns.groupby(returns.index.strftime("%Y-%m")).agg(lambda x:(1+x).prod()-1)
    annual=(1+returns).groupby(returns.index.year).prod()-1
    return dict(stats,**total.to_dict(),cycles=len(items),losses=int((items.pnl<0).sum()),
                failed=len(items)-len(closed),breaches=int((items.deficit>0).sum()),
                calls=int((items.transfer>0).sum()),peak_transfer=items.transfer.max(),
                peak_gap=items.deficit.max(),max_part_bp=items.max_part_bp.max(),
                marked_cycles=len(observed),marked_pnl=observed.pnl.sum(),min_year=annual.min(),
                positive_months=int((months>0).sum()),best_month=months.idxmax(),
                without_best=(1+months.drop(months.idxmax())).prod()-1)


def periods(frame):
    rows=[]
    for key,g in frame.groupby(KEY):
        for axis,group in [("year",g.date.dt.year),("month",g.date.dt.strftime("%Y-%m")),
                           ("btc",g.trend)]:
            for label,b in g.groupby(group):
                r=b["return"].to_numpy()
                rows.append(dict(zip(KEY,key))|dict(axis=axis,period=label,count=len(b),
                    mean_bp=r.mean()*10000,net=(1+r).prod()-1 if axis!="btc" else None,
                    pnl=(b.end-b.begin).sum()))
    return pd.DataFrame(rows)


def shocks(key,data):
    # Revalorar la primera pareja al instante, sin inventar una trayectoria ni pagos.
    t=FIRST
    a=data[0][t].open
    f=data[1][t].open
    m=data[2][t].open
    sc,fc=pair.fees("base")
    q=pair.size(D(4000),max(a*D("1.0012002"),pair.required(f,m,fc)))
    pos=pair.LinearPosition(t,D(4000),-q,f,fc)
    for shock,ds,df in [("up50",".50",".50"),("down50","-.50","-.50"),("basis5","0",".05")]:
        mark=m*(1+D(df))
        margin=pos.equity(mark)
        need=max(D(0),q*mark-margin)
        yield dict(symbol=key,shock=shock,q=q,spot_pnl=q*a*D(ds),futures_equity=margin,
                   margin_needed=need,uncovered=max(D(0),need-2000),
                   equity=CAPITAL-q*a*D(".0012002")+q*a*D(ds)+margin-4000)


def registration(path,spot):
    code=[Path("research")/f"{s}_0130.py" for s in ("pair","carry_data","study","charts","verify")]
    code+=[Path("research")/name for name in ("um.py","um_0120.py","report_0120.py","verify_0120.py")]
    code+=[Path("src/quant_backtest")/(name+".py") for name in
           ("data","execution","perpetual","regimes","reporting","binance_vision")]
    manifests=[src.ROOT/"sources.json",RAW/"sources.json",um.ROOT/"sources.json",
               um.ROOT/"supplements.json",um.ROOT/"corrections.json"]
    def hashes(files):
        return {p.as_posix():sha256(p.read_bytes()).hexdigest() for p in files}
    _write_json(path/"registration.json",dict(version="0.13.0",protocol=src.protocol(),spot=spot,
                code=hashes(code),manifests=hashes(manifests),python=python_version(),
                numpy=np.__version__,pandas=pd.__version__))



def run(output):
    if output.exists():
        raise FileExistsError(output)
    src.collect()
    um.inventory()
    rates=src.extra_rates()
    receipts={}
    coverage,cycles,daily,summary,shock=[],[],[],[],[]
    columns=["symbol","time"]
    for name in ("spot","perp","mark","index"):
        fields="open high low close"
        if name in ("spot","perp"):
            fields+=" volume quote trades"
        columns.extend(f"{name}_{field}" for field in fields.split())
    columns.extend(["paid_at","rate","payment_mark"])
    with staging_directory(output) as path,localcontext(ACCOUNTING_CONTEXT):
        with (compressed(path/"market.csv.gz",columns) as market,
              compressed(path/"equity.csv.gz",[*KEY,"start",*STATE,"drawdown"]) as trace,
              compressed(path/"payments.csv.gz",[*KEY,"start","time","rate","price","estimated","flow"]) as flow):
            for s in PRIORITY:
                data=src.panel(s,rates,receipts)
                if s=="BTCUSDT":
                    labels=classify([data[1][t].close for t in src.TIMES if t.hour==23])
                    trend=[state[0] for state in labels[:-1]]
                coverage.append(publish_market(market,s,data))
                shock.extend(shocks(s,data))
                for n in pair.HORIZONS:
                    for mode in pair.MODES:
                        key=s,n,mode
                        start=len(cycles)
                        values,r,stats=simulate(key,data,trace,flow,cycles)
                        items=pd.DataFrame(cycles[start:])
                        labels=dict(zip(KEY,key))
                        summary.append(labels|summarize(stats,items,pd.Series(r,index=DATES[:-1])))
                        daily.append(pd.DataFrame(labels|dict(date=DATES[:-1],begin=values.to_numpy()[:-1],
                            end=values.to_numpy()[1:],trend=trend)|{"return":r}))
                print(s,"completo")
        d=pd.concat(daily,ignore_index=True)
        b=pd.DataFrame(summary)
        for name,rows in [("cycles",cycles),("summary",b),("daily",d),("coverage",coverage),
                          ("catalog",list(src.catalog_counts())),("shocks",shock),("periods",periods(d))]:
            table(path,name,pd.DataFrame(rows))
        pivot=d[(d.days==30)&(d["mode"]=="base")].pivot(index="date",columns="symbol",values="return")
        table(path,"correlation",pivot.corr().reset_index())
        main=b[(b.days==30)&b.symbol.isin(um.SYMBOLS)]
        sample=main[main["mode"]=="base"].copy()
        for mode in ("half","cost2"):
            sample[mode]=sample.symbol.map(main[main["mode"]==mode].set_index("symbol").net)
        ci=interval(pivot.BTCUSDT,pivot.ETHUSDT)
        _write_json(path/"audit.json",dict(classification=decision(sample,ci[0]),mean_daily_ci95=ci,
                    days=len(pivot),series=len(b),cycles=len(cycles),cash_final=10000,opportunity_final=10609))
        table(path,"benchmarks",pd.DataFrame(dict(date=DATES,cash=10000.,
              opportunity=10000*1.03**(np.arange(len(DATES))/365))))
        dashboard(path)
        registration(path,receipts)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
