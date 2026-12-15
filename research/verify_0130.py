"""Reconciliación independiente CAR-01 a partir de precios sin fills y de los relojes UTC."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from research.verify_0120 import replica


def check(actual,expected,label):
    a,b=np.asarray(actual,float),np.asarray(expected,float)
    if a.shape!=b.shape or not np.allclose(a,b,rtol=0,atol=1e-7,equal_nan=True):
        raise ValueError(f"descuadre en {label}")


def verify(path):
    keys=["symbol","days","mode"]
    def read(name,dates=()):
        x=pd.read_csv(path/name,low_memory=False)
        for col in dates:
            x[col]=pd.to_datetime(x[col],format="ISO8601",utc=True)
        return x
    market=read("market.csv.gz",["time","paid_at"])
    payments=read("payments.csv.gz",["start","time"])
    cycles=read("cycles.csv",["start","exit","spot_exit","short_entry","short_exit"])
    hourly=read("equity.csv.gz",["start","time"])
    daily=read("daily.csv",["date"])
    totals=read("summary.csv").set_index(keys)
    if len(totals)!=75 or not totals.index.is_unique or len(cycles)!=2950:
        raise ValueError("cobertura incorrecta")
    booked=payments.groupby(keys+["start"])
    snapshots=hourly.groupby(keys+["start"])
    sessions=daily.groupby(keys)
    used=seen=0
    max_error=0.
    calendar=pd.date_range("2023-01-01 01:00",periods=731,freq="D",tz="UTC")
    for symbol,prices in market.groupby("symbol"):
        timeline=pd.date_range("2023-01-01",periods=17544,freq="h",tz="UTC")
        if not timeline.equals(pd.DatetimeIndex(prices.time)):
            raise ValueError("reloj de mercado")
        p=prices.reset_index(drop=True)
        spot,fut,mark,high=[p[name].to_numpy() for name in ("spot_open","perp_open","mark_open","mark_high")]
        funding=p.payment_mark.fillna(p.mark_open).to_numpy()
        for key,g in cycles[cycles.symbol==symbol].groupby(keys):
            _,days,mode=key
            scale=2 if mode=="cost2" else 1
            slip=.0002*scale
            equity=np.full(len(timeline),np.nan)
            capital=10000.
            peak_equity=capital
            drawdown=0.
            starts=calendar[:731-days:days+1]
            if not starts.equals(pd.DatetimeIndex(g.start)):
                raise ValueError("aperturas")
            for c in g.itertuples():
                i=timeline.get_loc(c.start)
                check(c.initial,capital,"reinversión")
                equity[i]=capital
                budget=.4*capital
                unit=max(spot[i]*(1+slip)*(1+.001*scale),
                         2*max(mark[i],fut[i])-fut[i]*(1-slip)*(1-.0005*scale))
                q=budget/unit
                participation=max(spot[i]/p.spot_quote[i-1],fut[i]/p.perp_quote[i-1])*q
                if participation>.001:
                    if c.status!="rejected" or c.end!=c.initial or c.q:
                        raise ValueError("filtro de liquidez")
                    continue
                check(c.q,q,"cantidad común")
                j=timeline.get_loc(c.spot_exit)
                k=i+int(mode=="lag")
                if c.short_entry!=timeline[k]:
                    raise ValueError("instante del short")
                l=timeline.get_loc(c.short_exit)
                buy,sell=spot[i]*(1+slip),spot[j]*(1-slip)
                short,cover=fut[k]*(1-slip),fut[l]*(1+slip)
                check([c.buy,c.sell,c.short,c.cover],[buy,sell,short,cover],"ejecuciones")
                sf=q*(buy+sell)*.001*scale
                ff=q*(short+cover)*.0005*scale
                sl=q*(spot[i]+spot[j]+fut[k]+fut[l])*slip
                check([c.spot_fees,c.perp_fees,c.slip],[sf,ff,sl],"costos")
                slots=np.arange(k,l+1)
                event=slots[(p.paid_at.iloc[k:l+1].gt(timeline[k]) &
                             p.paid_at.iloc[k:l+1].le(timeline[l])).to_numpy()]
                rates=p.rate.to_numpy()[event].copy()
                if mode=="negative":
                    rates.fill(-.0001)
                if mode=="half":
                    rates/=2
                flows=q*funding[event]*rates
                cycle_key=(*key,c.start)
                if len(event):
                    book=booked.get_group(cycle_key)
                    if not book.time.reset_index(drop=True).equals(p.paid_at.iloc[event].reset_index(drop=True)):
                        raise ValueError("instantes de pago")
                    check(book.flow,flows,"funding")
                    check(book.rate,rates,"tasas")
                    check(book.price,funding[event],"marca efectiva")
                    check(book.estimated,p.payment_mark.iloc[event].isna(),"aproximaciones")
                    used+=len(event)
                check([c.received,c.paid],[flows.clip(min=0).sum(),-flows.clip(max=0).sum()],"flujos firmados")
                # Exigencia plena a cada precio menos patrimonio de futuros antes de transferencias.
                payments_path=np.zeros(len(slots))
                payments_path[event-k]=flows
                acc=payments_path.cumsum()
                prior=acc-payments_path
                def need(price,cash):
                    return q*(2*price-short*(1-.0005*scale))-budget-cash
                req=need(mark[slots],prior)
                req[0]=max(0,req[0],need(fut[k],0))
                req[1:]=np.maximum(req[1:],need(high[k:l],acc[:-1]))
                req[event-k]=np.maximum(req[event-k],need(funding[event],np.minimum(prior,acc)[event-k]))
                req[-1]=max(req[-1],need(fut[l],acc[-1]))
                peak=req.max()
                check([c.transfer,c.deficit],[min(.2*capital,peak),max(0,peak-.2*capital)],"garantía")
                if (peak>.2*capital)!=(c.status=="deficit"):
                    raise ValueError("clasificación de déficit")
                if l< i+24*days and c.status!="deficit":
                    raise ValueError("cierre anticipado")
                end=capital+q*((sell-buy)+(short-cover))-sf-ff+flows.sum()
                max_error=max(max_error,abs(end-c.end))
                check(c.end,end,"cierre consolidado")
                check(c.basis_pnl,q*(fut[i]-spot[i]-fut[j]+spot[j]),"base")
                check(c.spot_pnl+c.perp_pnl,c.basis_pnl+c.lag_pnl,"atribución")
                # Revalorización independiente de cada cuenta, incluidos los desfases.
                t=np.arange(i,l+1)
                sp=budget+q*(np.where(t<j,spot[t],sell)-buy)-q*.001*scale*(buy+sell*(t>=j))
                fp=np.full(len(t),budget)
                fp[k-i:]+=q*(short-np.where(slots<l,mark[slots],cover))+acc-q*.0005*scale*(short+cover*(slots==l))
                eq=sp+fp+.2*capital
                running_peak=np.fmax.accumulate(np.r_[peak_equity,eq])[1:]
                peak_equity=running_peak[-1]
                dd=1-eq/running_peak
                drawdown=max(drawdown,np.nanmax(dd))
                equity[i+1:l+1]=eq[1:]
                if mode=="base":
                    snap=snapshots.get_group(cycle_key)
                    if not pd.DatetimeIndex(snap.time).equals(timeline[t]):
                        raise ValueError("reloj de valoración")
                    seen+=len(snap)
                    moved=np.minimum(.2*capital,np.maximum.accumulate(req))
                    check(snap.equity,eq,"patrimonio horario")
                    check(snap.drawdown,dd,"drawdown horario")
                    check(snap.reserve,.2*capital-moved,"reserva")
                    check(snap.spot_balance,sp,"spot")
                    check(snap.future_balance,fp+moved,"futuros")
                    check(snap.delta,np.zeros(len(eq)),"delta")
                    check(snap.net,np.where(t<j,q*(spot[t]-mark[t]),0),"nominal neto")
                capital=end
            session=sessions.get_group(key)
            values=pd.Series(equity).ffill().to_numpy()[1::24]
            check(session.begin,values[:-1],"saldo inicial diario")
            check(session.end,values[1:],"saldo final diario")
            check(session["return"],np.diff(values)/values[:-1],"retorno")
            check(totals.loc[key,"final"],capital,"capital final")
            check(totals.loc[key,"max_dd"],drawdown,"máxima caída")
            check(totals.loc[key,"cagr"],np.sqrt(capital/10000)-1,"CAGR")
            for column in ("fees","slip","funding","basis_pnl","spot_pnl","perp_pnl"):
                check(totals.loc[key,column],g[column].sum(),column)
    if (used,seen)!=(len(payments),len(hourly)):
        raise ValueError("movimientos sin conciliar")
    return dict(series=len(totals),cycles=len(cycles),payments=used,observations=seen,max_error=max_error)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    parser.add_argument("copy",nargs="?",type=Path)
    args=parser.parse_args()
    result=verify(args.output)
    if args.copy:
        result["identical_files"]=replica(args.output,args.copy)
    print(json.dumps(result,indent=2))
