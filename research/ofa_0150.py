"""OFA-01. Selección con velas cerradas y emparejamiento sin acceso a desenlaces."""
from collections import defaultdict
from datetime import datetime, timedelta, UTC
from decimal import Decimal as D

import pandas as pd

from quant_backtest.context import Structure
from quant_backtest.data import Candle
from research.ofa_data_0150 import DAYS, PRIORITY

STEP = timedelta(minutes=5)
SIDES = ("long","short")


def stamp(row):
    return datetime.fromisoformat(row["day"]).replace(tzinfo=UTC)+timedelta(minutes=row["minute"]+10)


def scan(symbol, day, bars):
    if symbol not in PRIORITY or day not in DAYS or len(bars)>288:
        raise ValueError("sesión ajena al registro")
    start = datetime.fromisoformat(day).replace(tzinfo=UTC)
    structure = Structure(width=2,interval=STEP)
    history, rows, pending = [], [], []
    counts = {side:defaultdict(int) for side in SIDES}
    for i,b in enumerate(bars.itertuples()):
        a,h,l,c,v,buy = (D(str(x)) for x in (b.open,b.high,b.low,b.close,b.volume,b.buy))
        if not (0<l<=min(a,c)<=max(a,c)<=h and 0<=buy<=v and v>0):
            raise ValueError("vela inválida")
        for row in pending:
            threshold = D(row["threshold"])
            row["confirmed"] = c>threshold if row["side"]=="long" else c<threshold
        pending = []
        if len(history)==20:
            volume = sum(x.volume for x in history)
            ranges = sum(x.high-x.low for x in history)
            delta = 2*buy-v
            for side,sign,level,edge in (("long",1,structure.low,l),("short",-1,structure.high,h)):
                tally = counts[side]
                tally["warm"] += 1
                near = level is not None and abs(edge-level)*10000<=level*5
                tally["contacts"] += int(near)
                if v*40 < volume*3 or not ranges or (a-c)*sign*80>ranges:
                    continue
                tally["limited_near"] += int(near)
                pressure = -sign*delta*5>=v*2
                neutral = abs(delta)*10<=v
                if not pressure and not (near and neutral):
                    continue
                threshold = max(h,level) if near and sign==1 else min(l,level) if near else None
                record = dict(symbol=symbol,day=day,minute=i*5,side=side,
                              role="pressure" if pressure else "neutral",near=near,
                              level=str(level) if level is not None else None,threshold=str(threshold) if near else None,
                              high=str(h),low=str(l),relative_delta=float(delta/v),
                              relative_volume=float(v*20/volume),adverse=float(max(0,(a-c)*sign)*20/ranges),
                              confirmed=None)
                rows.append(record)
                if near:
                    pending.append(record)
        bar = Candle(start+i*STEP,a,h,l,c,v)
        structure.update(bar)
        history.append(bar)
        if len(history)>20:
            history.pop(0)
    return rows, [dict(symbol=symbol,day=day,side=k,**v) for k,v in counts.items()]


def quarter(levels,low,high,side):
    """Cuarto exacto con frontera incluida. No sumar floats para resolver un empate."""
    lo,hi = D(str(low)),D(str(high))
    buy = sell = D(0)
    for p,b,s in levels[["price","buy","sell"]].itertuples(index=False,name=None):
        price = D(str(p))
        distance = price-lo if side=="long" else hi-price
        if 4*distance<=hi-lo:
            buy += D(str(b))
            sell += D(str(s))
    extreme = sell>=3*buy if side=="long" else buy>=3*sell
    return buy,sell,extreme and buy+sell>0


def match(rows):
    controls = defaultdict(list)
    used = defaultdict(list)
    events = []
    ordered = sorted(rows,key=lambda r:(stamp(r),r["symbol"],r["side"]))
    for r in ordered:
        if not r["near"] or not r["confirmed"]:
            continue
        t = stamp(r)
        start = t-2*STEP
        end = t+timedelta(minutes=30,seconds=2)
        invalid = end.date()!=start.date()
        s = r["symbol"]
        key = s,r["side"],t.hour//6
        if r["role"]=="neutral":
            if not invalid:
                controls[key].append((start,end,r))
            continue
        if not r["extreme"]:
            continue
        event = dict(r,signal=t.isoformat(),control_day=None,control_minute=None)
        events.append(event)
        def occupied(a,b):
            return any(a<=y and b>=x for x,y in used[s])
        if invalid:
            event["status"]="censored"
        elif occupied(start,end):
            event["status"]="overlap"
        else:
            used[s].append((start,end))
            event["status"]="unmatched"
            for a,b,control in reversed(controls[key]):
                if start-a>timedelta(days=28):
                    break
                if b<start and not occupied(a,b):
                    used[s].append((a,b))
                    event.update(status="paired",control_day=control["day"],control_minute=control["minute"])
                    break
    return events
