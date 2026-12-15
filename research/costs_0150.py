"""Referencias hipotéticas a puntas observadas. Importes en USDT."""
from decimal import Decimal as D, localcontext

from quant_backtest.execution import ACCOUNTING_CONTEXT


def pick(x,t,latency):
    if type(latency)!=int or not 0<=latency<2000:
        raise ValueError("latencia en ms inválida")
    mask = ((x.transaction_time>t+latency) & (x.event_time>t+latency)
            & (x.event_time<=t+2000) & (x.event_time>=x.transaction_time))
    rows = x.loc[mask].sort_values(["event_time","update_id"])
    return rows.to_dict("records")[0] if not rows.empty else None


def evaluate(side,a,b,flows):
    if side not in ("long","short"):
        raise ValueError("dirección inválida")
    if a is None or b is None:
        return dict(status="missing")
    if a["event_time"]>=b["event_time"]:
        return dict(status="clock")
    with localcontext(ACCOUNTING_CONTEXT):
        sign = 1 if side=="long" else -1
        def pair(r):
            return D(str(r["best_bid_price"])),D(str(r["best_ask_price"]))
        bid,ask = pair(a)
        bid2,ask2 = pair(b)
        if not (0<bid<ask and 0<bid2<ask2):
            return dict(status="invalid")
        entry,exit_price = (ask,bid2) if sign==1 else (bid,ask2)
        qty = D(100)/entry
        if any(D(str(r[k]))<qty for r in (a,b) for k in ("best_bid_qty","best_ask_qty")):
            return dict(status="size")
        funding = D(0)
        for when,rate,mark in flows:
            if a["event_time"]<when<=b["event_time"]:
                if mark is None or not D(str(mark)).is_finite() or D(str(mark))<=0:
                    return dict(status="mark")
                funding -= sign*qty*D(str(rate))*D(str(mark))
        mid,mid2 = (bid+ask)/2,(bid2+ask2)/2
        gross_mid = sign*qty*(mid2-mid)
        gross = sign*qty*(exit_price-entry)
        fee = D(".0005")*qty*(entry+exit_price)
        net = gross-fee+funding
        e = entry*(1+sign*D(".0002"))
        z = exit_price*(1-sign*D(".0002"))
        stress = qty*(sign*(z-e)-D(".0005")*(e+z))+funding
        return dict(status="ok",qty=qty,entry=entry,exit=exit_price,mid=mid,exit_mid=mid2,
                    entry_spread_bp=(ask-bid)*10000/mid,exit_spread_bp=(ask2-bid2)*10000/mid2,
                    favorable=gross_mid>0,mid_bp=gross_mid*100,cross_bp=(gross_mid-gross)*100,
                    gross_bp=gross*100,fee_bp=fee*100,funding_bp=funding*100,
                    net_bp=net*100,stress_bp=stress*100,
                    example="favorable" if net>0 and stress>0 else "desfavorable" if net<0 else "ambiguo")
