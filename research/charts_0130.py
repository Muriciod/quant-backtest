"""Informe HTML autónomo. Gráficos SVG de las series conciliadas de CAR-01."""
import numpy as np
import pandas as pd

INK="#172d45"
TEAL="#007568"
RED="#bf4830"
GOLD="#9f6708"
RULE="#d8e0e4"
NAMES={"base":"Base","cost2":"Costos ×2","half":"Tasa ×½","negative":"−1 pb","lag":"Demora 1 h"}


def svg(height):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 540 {height}" fill="{INK}" font-size="12">'


def plot(title,*series):
    vals=np.concatenate([np.asarray(data) for _,data in series])
    low,high=np.nanmin(vals),np.nanmax(vals)
    scale=max(high-low,1e-8)
    def y(v):
        return 123-111*(v-low)/scale
    out=[f'<section><h3>{title}</h3>',svg(151)]
    for v in (high,(high+low)/2,low):
        h=y(v)
        out.append(f'<path stroke="{RULE}" d="M79 {h}H530"/><text x="72" y="{h+4}" text-anchor="end">{v:,.2f}</text>')
    for x,label in ((79,"ene 23"),(304,"ene 24"),(486,"dic 24")):
        out.append(f'<text x="{x}" y="145">{label}</text>')
    for color,data in series:
        cmd="M"
        path=[]
        for i,v in enumerate(data):
            if not np.isfinite(v):
                cmd="M"
                continue
            path.append(f"{cmd}{79+451*i/(len(data)-1):.1f} {y(v):.2f}")
            cmd="L"
        out.append(f'<path d="{"".join(path)}" stroke="{color}" stroke-width="1.45" fill="none"/>')
    return "".join(out)+"</svg></section>"


def stress(cycles):
    g=cycles[cycles.status!="rejected"]
    width=max(1.,g.net_return.abs().max()*10000)
    out=[svg(185),f'<path d="M312 7V158" stroke="{INK}"/>']
    for i,(mode,label) in enumerate(NAMES.items()):
        y=20+i*31
        rows=g[g["mode"]==mode]
        out.append(f'<text x="4" y="{y+4}">{label} ({len(rows)})</text><path stroke="{RULE}" d="M108 {y}H516"/>')
        for j,row in enumerate(rows.itertuples()):
            bp=row.net_return*10000
            x=312+bp/width*204
            color=RED if row.status=="deficit" else TEAL
            out.append(f'<circle cx="{x:.2f}" cy="{y+3*(j%5-2)}" r="3.4" fill="{color}" opacity=".73">'
                       f'<title>{bp:+.2f} pb</title></circle>')
    return "".join(out)+f'<text x="102" y="177">−{width:.1f} pb</text><text x="308" y="177">0</text><text x="474" y="177">+{width:.1f}</text></svg>'


def details(row,cycles,trace,daily,market):
    dates=pd.DatetimeIndex(daily.date)
    eq=np.r_[daily.begin.to_numpy(),daily.end.iloc[-1]]
    # Cada ciclo reinicia los PnL. Sumar el resultado realizado de los anteriores una sola vez.
    cols=["spot_pnl","perp_pnl","funding"]
    prior=cycles[cycles["mode"]=="base"].set_index("start")[cols].fillna(0).cumsum().shift(fill_value=0)
    current=trace.set_index("time")
    total=current[cols]+prior.reindex(current.start).to_numpy()
    pnl=total.reindex(dates,method="ffill").fillna(0.)
    margin=current.reindex(dates)
    dd=current.drawdown.resample("24h",offset="1h").max().reindex(dates).ffill().fillna(0.)
    basis=(market.perp_open/market.spot_open-1)*10000
    charts=[
        plot('Patrimonio · <b>carry</b> / <em>3 % anual</em>',(GOLD,10000*1.03**(np.arange(len(eq))/365)),(TEAL,eq)),
        plot('PnL de precio · <b>spot</b> / <i>perpetuo</i>',(TEAL,pnl.spot_pnl),(RED,pnl.perp_pnl)),
        plot('Funding acumulado antes de costos',(TEAL,pnl.funding)),
        plot('Base del mercado · pb sobre spot',(INK,basis)),
        plot('Peor drawdown horario del día · %',(RED,-100*dd)),
        plot('En posición · <b>equity de futuros</b> / <em>reserva</em>',
             (TEAL,margin.future_balance),(GOLD,margin.reserve)),
        plot('Margen libre sobre cobertura 1× · antes de salir',
             (INK,margin.free_margin.where(margin.gross>0))),
        '<section><h3>Retorno por ciclo · <b>ordinario</b> / <i>déficit</i></h3>'+stress(cycles)+'</section>']
    return (f'<details id="{row.symbol}{row.days}" {"open" if row.symbol=="BTCUSDT" and row.days==30 else ""}>'
            f'<summary>{row.symbol[:-4]} · {row.days} días &nbsp; {row.net:+.2%} &nbsp; '
            f'· {row.cycles-row.failed} de {row.cycles} entradas · {row.breaches} con déficit</summary>'
            '<div class="grid">'+"".join(charts)+'</div></details>')


def dashboard(path):
    def read(name,dates=()):
        return pd.read_csv(path/name,parse_dates=list(dates),low_memory=False)
    b=read("summary.csv")
    base=b[b["mode"]=="base"]
    c=read("cycles.csv",["start"]).groupby(["symbol","days"])
    t=read("equity.csv.gz",["start","time"]).groupby(["symbol","days"])
    d=read("daily.csv",["date"]).groupby(["symbol","days","mode"])
    prices=read("market.csv.gz",["time"])
    m=prices[prices.time.dt.hour==1].groupby("symbol")
    periods=read("periods.csv")
    g=periods[(periods.axis=="month")&(periods.days==30)&(periods["mode"]=="base")]
    monthly=g.pivot(index="period",columns="symbol",values="net")[base.symbol.unique()].T
    html=["""<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>CAR-01 · Carry cripto</title>
<style>
body{background:#f3f6f6;color:#172d45;font:16px/1.5 system-ui;margin:auto;max-width:1120px;padding:3vw}
h1{font:600 clamp(28px,5vw,52px)/1.1 Georgia;margin:.3em 0} h2{margin:1.4em 0 .4em}h3{font-size:15px}
b,a{color:#007568} i{color:#bf4830} em{color:#9f6708} i,em{font-style:normal}
details,.table{background:white;padding:12px;border:1px solid #d8e0e4;margin:8px 0;border-radius:8px;overflow:auto}
summary{cursor:pointer;font-weight:650} .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(420px,100%),1fr));gap:0 20px}
table{border-collapse:collapse;font-variant-numeric:tabular-nums;width:100%;text-align:right;font-size:14px}
td,th{padding:6px;white-space:nowrap;border-bottom:1px solid #e0e6e9} svg{width:100%}p{max-width:90ch}
</style><body><b>QUANT BACKTEST &nbsp; / &nbsp; CAR-01 &nbsp; / &nbsp; 2023–2024 UTC</b>
<h1>¿Cuánto queda del funding?</h1>
<p>Compra spot y venta del perpetuo por la misma cantidad. Simulaciones separadas con 10.000 USDT por activo.
Los cierres por déficit son hipotéticos. Los retornos incluyen días sin exposición.</p>
<h2>Comparación a 30 días</h2><div class="table"><table>
<tr><th>Activo</th><th>Final</th><th>Neto</th><th>Anual</th><th>Funding</th><th>Base</th><th>Costos</th><th>DD máx.</th></tr>"""]
    for r in base[base.days==30].itertuples():
        html.append(f'<tr><th>{r.symbol[:-4]}</th><td>{r.final:,.2f}</td><td>{r.net:+.2%}</td><td>{r.cagr:+.2%}</td>'
                    f'<td>{r.funding:+.2f}</td><td>{r.basis_pnl:+.2f}</td><td>{r.fees+r.slip:.2f}</td><td>{r.max_dd:.2%}</td></tr>')
    html.append('</table></div><h2>Meses de origen · 30 días en puntos básicos</h2>')
    for i in (0,12):
        html.append(f'<div class="table"><table><tr><th>{monthly.columns[i][:4]}</th>'+
                    "".join(f"<th>{j:02d}</th>" for j in range(1,13))+"</tr>")
        for symbol,values in monthly.iloc[:,i:i+12].iterrows():
            html.append(f'<tr><th>{symbol[:-4]}</th>')
            for v in values:
                color="#fce2d9" if v<0 else "#d4f1e9" if v>0 else "#f3f6f6"
                html.append(f'<td style="background:{color}">{v*10000:+.1f}</td>')
            html.append("</tr>")
        html.append("</table></div>")
    html.append("""<h2>Trayectoria y estrés por activo</h2>
<p>Abrí cada fila para inspeccionar el escenario base. Valores diarios a las 01 UTC en USDT salvo indicación.
El patrimonio de entrada es anterior a las comisiones. La base incluye los días en efectivo.
Las garantías solo se muestran durante ciclos. Cada punto de estrés representa un ciclo iniciado, sin contar rechazos.
Se superponen los retornos cercanos. El eje horizontal cambia entre paneles.</p>""")
    for days in (30,7,180):
        for row in base[base.days==days].itertuples():
            key=row.symbol,days
            html.append(details(row,c.get_group(key),t.get_group(key),d.get_group((*key,"base")),m.get_group(row.symbol)))
    html.append('<p><a href="summary.csv">Resumen CSV</a> · <a href="cycles.csv">Ciclos</a> · <a href="periods.csv">Períodos</a></p></body></html>')
    (path/"carry.html").write_text("\n".join(html),encoding="utf8",newline="\n")
