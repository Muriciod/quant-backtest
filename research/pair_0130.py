"""Una compra spot y un short lineal. Importes en USDT, reloj UTC y garantía segregada."""
from datetime import timedelta
from decimal import Decimal as D, ROUND_DOWN, localcontext

from quant_backtest.execution import ExecutionCosts, Side, BPS, ZERO
from quant_backtest.perpetual import LinearPosition
from research.um import START, END, H

FIRST=START+H
LAST=END-23*H
DAY=timedelta(days=1)
MODES=("base","cost2","half","negative","lag")
HORIZONS=(7,30,180)
CAPITAL=D(10000)


def starts(days):
    return [FIRST+i*DAY for i in range(0,(LAST-FIRST).days-days+1,days+1)]


def fees(mode):
    scale=2 if mode=="cost2" else 1
    return ExecutionCosts(10*scale,10*scale,2*scale), ExecutionCosts(5*scale,5*scale,2*scale)


def required(price,mark,cost):
    """Garantía de apertura por unidad, incluido el control a marca y a precio negociado."""
    fill=price*(1-cost.slippage_bps/BPS)
    return 2*max(price,mark)-fill+fill*cost.entry_fee_bps/BPS


def size(budget,unit):
    # Dejar seis dígitos de guarda para operaciones posteriores con 34 cifras.
    with localcontext(prec=28,rounding=ROUND_DOWN):
        return budget/unit


def cycle(start,days,capital,mode,data,snapshot,payment):
    # El llamador mantiene ACCOUNTING_CONTEXT durante el ciclo.
    planned=start+days*DAY
    lag=int(mode=="lag")*H
    if (mode not in MODES or days<1 or not FIRST<=start<planned or planned+lag>=END
            or start.utcoffset()!=timedelta(0) or start.time()!=FIRST.time()):
        raise ValueError("ciclo fuera del calendario")
    spot,perp,marks,_,rates=data
    sc,fc=fees(mode)
    budget=capital*D(".4")
    reserve=capital-2*budget
    previous=start-H
    s0=spot[start].open
    f0=perp[start].open
    unit=s0*(1+sc.slippage_bps/BPS)*(1+sc.entry_fee_bps/BPS)
    q=size(budget,max(unit,required(f0,marks[start].open,fc)))
    bp=None
    if spot[previous] and spot[previous].quote_asset_volume and perp[previous].quote_asset_volume:
        bp=max(s0/spot[previous].quote_asset_volume,f0/perp[previous].quote_asset_volume)*q*BPS
    entry=dict(start=start,planned=planned,initial=capital,entry_bp=bp)
    if bp is None or bp>10:
        return dict(entry,end=capital,status="rejected",exit=start,q=ZERO,pnl=ZERO,net_return=ZERO)
    buy=sc.fill(Side.BUY,s0,q*s0*(1+sc.slippage_bps/BPS),ZERO)
    q=buy.quantity
    spot_cash=budget-buy.notional-buy.fee
    transfer=deficit=received=paid=proxy=ZERO
    charges=estimated=0
    fills=[buy]
    pos=sell=settled=None
    cancelled=False
    max_part=q*s0*BPS/spot[previous].quote_asset_volume
    max_delta=ZERO
    t=start

    def cover(need):
        nonlocal transfer,reserve,deficit
        if need<=0:
            return
        moved=min(reserve,need+D("1e-24"))
        transfer+=moved
        reserve-=moved
        if pos is not None:
            pos.capital+=moved
        deficit=max(deficit,need-moved)

    def ensure(mark,flow=ZERO):
        cover(q*mark-pos.equity(mark)-min(flow,ZERO))

    while True:
        unwind=bool(deficit or cancelled)
        s=spot[t].open if spot[t] else None
        f,m=perp[t].open,marks[t].open
        if t==start+lag:
            need=q*required(f,m,fc)-budget
            if need>reserve or not perp[t-H].quote_asset_volume or q*f*BPS/perp[t-H].quote_asset_volume>10:
                cancelled=True
            else:
                cover(need)
                pos=LinearPosition(t,budget+transfer,-q,f,fc)
                max_part=max(max_part,q*f*BPS/perp[t-H].quote_asset_volume)
        if pos and not pos.closed:
            # El máximo de la hora anterior solo se conoce una vez cerrada.
            if t>start+lag:
                ensure(marks[t-H].high)
                unwind=bool(deficit)
            ensure(m)
            closing=unwind or t>=planned+lag
            if t in rates and rates[t][0]>start+lag and (not closing or rates[t][0]==t):
                when,rate,observed=rates[t]
                if not t<=when<t+H:
                    raise ValueError("desfase de funding")
                rate=D("-.0001") if mode=="negative" else rate/2 if mode=="half" else rate
                mark=m if observed is None else observed
                flow=q*mark*rate
                ensure(mark,flow)
                if deficit or closing:
                    # Cierre hipotético o cargo simultáneo. El motor exige tiempos
                    # crecientes, por eso el último flujo se integra al mismo cierre.
                    pos.funding+=flow
                else:
                    pos.fund(when,rate,mark)
                received+=max(flow,ZERO)
                paid-=min(flow,ZERO)
                charges+=1
                estimated+=observed is None
                if observed is None:
                    proxy+=flow
                payment(dict(time=when,rate=rate,price=mark,estimated=observed is None,flow=flow))

        if not sell and s and (t>=planned or unwind):
            sell=sc.fill(Side.SELL,s,ZERO,q)
            spot_cash+=sell.notional-sell.fee
            fills.append(sell)
            spot_exit=t
            if spot[t-H] and spot[t-H].quote_asset_volume:
                max_part=max(max_part,q*s*BPS/spot[t-H].quote_asset_volume)
            else:
                max_part=D("Infinity")
        if pos and not pos.closed and (t>=planned+lag or unwind):
            ensure(f)
            future_exit=t
            max_part=max(max_part,q*f*BPS/perp[t-H].quote_asset_volume)
            if deficit:
                # El cierre normal rechaza nominal > patrimonio. Nunca inyectar capital.
                exit_fill=f*(1+fc.slippage_bps/BPS)
                exit_fee=q*exit_fill*fc.exit_fee_bps/BPS
                settled=pos.equity(exit_fill)-exit_fee
                pos.closed=True
            else:
                result=pos.close(t,f)
                exit_fill=result.exit
                exit_fee=result.fees-pos.entry_fee
                settled=pos.capital+result.net
        live=pos is not None and not pos.closed
        sq=ZERO if sell else q
        fq=-q if live else ZERO
        spot_value=spot_cash if sell else spot_cash+q*s if s else None
        fut_value=pos.equity(m) if live else settled if settled is not None else budget
        equity=spot_value+fut_value+reserve if spot_value is not None else None
        sf=sum(x.fee for x in fills)
        ss=sum(x.slippage for x in fills)
        ff=pos.entry_fee if pos else ZERO
        fs=q*(pos.reference-pos.entry) if pos else ZERO
        if settled is not None:
            ff+=exit_fee
            fs+=q*(exit_fill-perp[future_exit].open)
        delta=sq+fq
        max_delta=max(max_delta,abs(delta))
        spnl=spot_value-budget+sf+ss if spot_value is not None else None
        fpnl=fut_value-budget-transfer-received+paid+ff+fs
        snapshot(dict(time=t,spot=s,perp=f,mark=m,basis=f-s if s else None,spot_balance=spot_value,
                      spot_cash=spot_cash,future_balance=fut_value,reserve=reserve,
                      committed=(buy.notional+buy.fee if sq else ZERO)+(pos.capital if live else ZERO),
                      equity=equity,spot_pnl=spnl,perp_pnl=fpnl,funding=received-paid,costs=sf+ff+ss+fs,
                      delta=delta,net=sq*s+fq*m if s else None,gross=sq*s-fq*m if s else None,
                      free_margin=fut_value+fq*m,transfer=transfer,deficit=deficit))
        if sell and (settled is not None or cancelled):
            break
        t+=H
        if t>=END:
            raise ValueError("ciclo sin salida anterior a la reserva")

    basis=q*((f0-s0)-(perp[spot_exit].open-sell.reference_price)) if pos else ZERO
    funding=received-paid
    costs=sf+ff+ss+fs
    if abs(equity-capital-(spnl+fpnl+funding-costs))>D("1e-20"):
        raise ArithmeticError("falló identidad contable")
    return dict(entry,exit=t,spot_exit=spot_exit,short_entry=start+lag if pos else None,
                short_exit=future_exit if pos else None,end=equity,q=q,
                status="cancelled" if cancelled else "deficit" if deficit else "closed",
                buy=buy.price,sell=sell.price,short=pos.entry if pos else None,
                cover=exit_fill if pos else None,spot_pnl=spnl,perp_pnl=fpnl,basis_pnl=basis,
                lag_pnl=spnl+fpnl-basis,received=received,paid=paid,funding=funding,
                estimated=estimated,charges=charges,proxy=proxy,after_cost=funding-costs,
                spot_fees=sf,perp_fees=ff,fees=sf+ff,slip=ss+fs,spot_slip=ss,perp_slip=fs,
                transfer=transfer,deficit=deficit,max_delta=max_delta,max_part_bp=max_part,
                exit_alert=max_part>10,
                pnl=equity-capital,net_return=equity/capital-1)
