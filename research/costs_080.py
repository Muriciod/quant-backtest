"""Vista local de las distribuciones agregadas. No requiere conexión ni JavaScript."""
import argparse
from html import escape
from pathlib import Path

import pandas as pd


def interval(bucket):
    a,b = bucket[1:-1].split(",")
    return max(0,float(a)),float(b)


def section(data, axis, scenario):
    subset = data[(data.axis==axis) & (data.scenario==scenario) & (data.symbol=="all")]
    rows = list(subset.itertuples())
    if axis != "strategy":
        rows.sort(key=lambda row:interval(row.bucket))
    out = ['<table><thead><tr><th>Grupo</th><th>Trades</th><th>P10</th>'
           '<th class="bar">Distribución en R</th><th>P50</th><th>P90</th>'
           '<th>Media</th><th>TP con pérdida</th></tr></thead><tbody>']
    for r in rows:
        label = escape(r.bucket)
        if axis != "strategy":
            a,b = interval(r.bucket)
            label = f"{a:g}–{b:g}" if b < float("inf") else f"&gt;{a:g}"
        out.append(f'<tr><th>{label}</th><td>{r.n}</td><td>{r.p10:.3f}</td>'.replace(".",","))
        out.append(f'<td class="bar"><div><i style="left:{r.p10*100}%;width:{(r.p90-r.p10)*100}%"></i>'
                   f'<b style="left:{r.p25*100}%;width:{(r.p75-r.p25)*100}%"></b>'
                   f'<em style="left:{r.p50*100}%"></em></div></td>')
        out.append(f'<td><strong>{r.p50:.3f}</strong></td><td>{r.p90:.3f}</td>'
                   f'<td>{r.avg:.3f}</td><td>{r.tp_losses}</td></tr>'.replace(".",","))
    return "".join(out)+"</tbody></table>"


def render(folder, output):
    old = pd.read_csv(folder/"audit_distributions.csv")
    new = pd.read_csv(folder/"new_distributions.csv")
    page = ["""<!doctype html><html lang="es"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Costos por operación · Quant Backtest 0.8.0</title>
<style>
body{margin:auto;padding:4vw;max-width:1080px;background:#f7f8f4;color:#14283a;font:16px/1.5 system-ui}
h1{font-size:clamp(32px,5vw,54px);letter-spacing:-.045em;margin:.3em 0;line-height:1.1}
p{max-width:78ch}small,strong{color:#006958}small{letter-spacing:.11em;font-weight:700}
h2{font-size:18px;margin:32px 0 8px}article{overflow-x:auto}
table{width:100%;border-collapse:collapse;white-space:nowrap;font-variant-numeric:tabular-nums;font-size:14px}
th,td{text-align:right;padding:9px;border-bottom:1px solid #d6dedb}
th:first-child{text-align:left}thead{color:#486070;font-size:13px}
.bar{width:36%;min-width:205px;text-align:center}
div{height:20px;position:relative;background:repeating-linear-gradient(to right,#dbe3e3 0 1px,transparent 1px 25%)}
i,b,em{position:absolute;background:#007763;top:9px;height:2px}
b{background:#65c3ac;top:4px;height:12px}
em{width:3px;background:#112939;top:1px;height:18px}
section{display:none}input{margin:24px 6px 0 12px;accent-color:#087460}
label{cursor:pointer}input:checked+label{font-weight:700;color:#006958}
#base:checked~.base,#reduced:checked~.reduced,#stress:checked~.stress{display:block}
@media print{section{display:block;break-before:page}input,label{display:none}}
</style><body><small>QUANT BACKTEST · 0.8.0 &nbsp; / &nbsp; BTC + ETH · 2023–2024</small>
<h1>Cuánto cuesta cada operación</h1>
<p>Comisiones y deslizamiento de ambas ejecuciones, divididos por la pérdida prevista al stop.
Cada gráfico va de 0 a 1 R. La línea abarca los percentiles 10 a 90, la banda verde contiene el 50 % central y la marca oscura indica la mediana.</p>
<p>Los grupos de distancia y duración reúnen A, B y C de 0.7.0. La comparación por regla añade la continuación filtrada D y su control D0. Cada fila pondera por operación.</p>"""]
    scenarios = {"base":"Base", "reduced":"Reducido", "stress":"Estrés"}
    for key,label in scenarios.items():
        page.append(f'<input type="radio" name="cost" id="{key}" {"checked" if key=="base" else ""}>'
                    f'<label for="{key}">{label}</label>')
    for key,label in scenarios.items():
        page.append(f'<section class="{key}"><h2>{label} · Distancia desde la apertura al stop en pb</h2><article>')
        page.append(section(old,"stop_bp",key))
        page.append('</article><h2>Duración en minutos · cota superior</h2><article>')
        page.append(section(old,"minutes_upper",key))
        page.append('</article><h2>Regla de entrada</h2><article>')
        page.append(section(pd.concat([old,new]),"strategy",key))
        page.append('</article></section>')
    page.append("""<p>Intervalos abiertos a la izquierda y cerrados a la derecha. TP con pérdida cuenta objetivos alcanzados con resultado neto negativo. Se omiten grupos vacíos.</p>
<p>A · Retroceso al VWAP &nbsp; B · Barrido &nbsp; C · Cambio de estructura y VWAP &nbsp;
D · Continuación 4H &nbsp; D0 · Continuación sin filtro económico</p>
<p>Base 10/12/5 pb. Reducido 2/2/1 y estrés 25/25/20 son hipotéticos. Orden de tasas por entrada, salida y deslizamiento por lado.</p></body></html>""")
    with output.open("x",encoding="utf-8",newline="\n") as f:
        f.write("\n".join(page))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    render(args.folder,args.output)
