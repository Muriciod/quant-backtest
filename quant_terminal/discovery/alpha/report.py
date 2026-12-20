"""Informe ASD-04. Solo los finalistas y las elecciones tienen replay en la interfaz."""
from collections import Counter, defaultdict
from html import escape
from math import ceil, floor, fsum

from ..adaptive.report import OUTCOME, WHY, explain, listed
from ..futures.report import _window

REASONS = WHY | dict(consistency="Menos de dos interiores positivos", cash="Elección de efectivo",
                     drawdown="Caída excesiva", exposure="Exceso de exposición",
                     pooled_count="Cierres conjuntos insuficientes", pooled_days="Pocos días en conjunto",
                     dependency="Dependencia de beneficios", unknown="Contexto desconocido",
                     adverse="Neto adverso no positivo")
SCENARIOS = {"iid":"Ruido independiente", "common":"Factor común", "tails":"Colas pesadas",
             "dependence":"Dependencia temporal", "friction":"Señal inferior a costos",
             "positive":"Señal larga", "negative":"Señal corta", "partial":"Señal localizada",
             "break":"Cambio de régimen"}


def _histogram(scores):
    if not scores:
        return []
    low = floor(min(scores))
    width = max(1, ceil((max(scores)-low)/8))
    counts = [0]*8
    for value in scores:
        counts[min(7, floor((value-low)/width))] += 1
    return [[low+i*width, low+(i+1)*width, n] for i,n in enumerate(counts)]


def _state(row,selected):
    if selected[row["fold"]]==row["rule"]["number"]:
        return "selected"
    return "pruned" if row["pruned"] else "eligible" if row["eligible"] else "failed"


def statistics(rows,selected):
    groups = {key:defaultdict(Counter) for key in ("family","step","model","context")}
    reasons, first, totals = Counter(), Counter(), Counter()
    values = defaultdict(list)
    amounts = defaultdict(list)
    distinct = {key:set() for key in ("signature","similarity","forecast_sha")}
    for _,row in rows:
        rule,m = row["rule"],row["metrics"]
        status = _state(row,selected)
        if row["pruned"] and (row["score"] is not None or row["eligible"]):
            raise ValueError("Una poda no puede competir.")
        if status=="selected" and not row["eligible"]:
            raise ValueError("Inconsistencia en la elección guardada.")
        for key,group in groups.items():
            stats = group[str(rule[key])]
            stats["total"] += 1
            stats[status] += 1
            if not row["pruned"]:
                stats["completed"] += 1
                for scenario in ("net","adverse"):
                    amounts[key,str(rule[key]),scenario].append(m[scenario])
        codes = list(dict.fromkeys(reason for _,_,reason in row["reasons"]))
        if status=="eligible":
            codes = ["outscored"]
        reasons.update(codes)
        first.update(codes[:1])
        if row["score"] is not None:
            values["score"].append(row["score"])
            for key,value in row["components"].items():
                values[key].append(value)
        for key,seen in distinct.items():
            seen.add((row["fold"],row["periods"],row[key]))
        totals.update(dict(inside=1,windows=row["periods"],pruned=int(row["pruned"]),
                           eligible=int(row["eligible"]),selected=int(status=="selected"),
                           empty=int(m["count"]==0),positive=int(m["net"]>0),
                           positive_both=int(m["positive_both"]==3),operations=m["count"],
                           simulations=row["simulations"],fits=row["fits"],predictions=row["predictions"]))
    if sum(first.values())+totals["selected"]!=totals["inside"] or totals["selected"]!=sum(v is not None for v in selected):
        raise ValueError("Faltan decisiones en el recuento de ensayos.")
    for (key,name,scenario),samples in amounts.items():
        groups[key][name][scenario] = fsum(samples)
    return dict(groups=groups,reasons=reasons,first=first,totals=totals,
                distinct={k:len(seen) for k,seen in distinct.items()},
                histograms={k:_histogram(scores) for k,scores in values.items()})


def _row(row,key):
    return {k:row[k] for k in ("stage","fold","rule","periods","metrics","score","reasons","components",
                                 "eligible","pruned","fits","predictions","simulations")} | {"key":key}


def summary(log):
    from .campaign import trials
    from .runtime import diagnostic
    from .search import decision
    if log.meta["config"]["source"]=="calibration":
        return dict(calibration=log.detail("calibration"),
                    explanation="Calibración sintética reducida. La precisión de la búsqueda profunda sigue sin establecerse.")
    rows,outer = [],[]
    audited = 0
    for i in range(3):
        key = f"e{i}"
        r = _row(log.detail(key),key)
        rows.append(r)
        outer.append(r)
        if f"a{i}" in log.slots:
            audited += log.detail(f"a{i}")["simulations"]
        if r["rule"]:
            finalist = _row(log.detail(f"f{i}"),f"f{i}")
            if finalist["rule"]!=r["rule"] or not finalist["eligible"]:
                raise ValueError("No coincide la elección congelada del corte.")
            audited += finalist["simulations"]
            rows.append(finalist)
    selected = [r["rule"]["number"] if r["rule"] else None for r in outer]
    result = decision(outer)
    stats = statistics(trials(log),selected)
    t = stats["totals"]
    return dict(decision=result,selected=selected,outer=[r["metrics"] for r in outer],calibration=diagnostic(),
                explanation=OUTCOME[result["outcome"]],stats=stats,rows=rows,why=REASONS,
                evaluated=t["inside"],operations=t["operations"],favorable=sum(not r["reasons"] for r in outer),
                audit_simulations=audited,simulations=t["simulations"]+48+audited+sum(r["simulations"] for r in outer))


def _page(log,fold,offset,filters,sort):
    from .search import GRID
    fields = {"family","model","step","state","number","context"}
    if (type(fold) is not int or fold not in range(3) or type(offset) is not int or offset<0
            or type(filters) is not dict or filters.keys()-fields
            or any(type(x) is not str for x in filters.values()) or sort not in ("ordinal","score","net")):
        raise ValueError("Filtro de ensayos inválido.")
    selected = log.detail("report")["selected"]
    matches = []
    for key,event in log.slots.items():
        if not key.startswith(f"i{fold}-"):
            continue
        rank = event["rank"]
        rule = GRID[rank["number"]-1]
        r = rank|dict(rule=rule,fold=fold)
        if any(v and v!=(_state(r,selected) if k=="state" else str(rule[k])) for k,v in filters.items()):
            continue
        order = 0 if sort=="ordinal" else -rank["net"] if sort=="net" else (
            -r["score"] if r["score"] is not None else float("inf"))
        matches.append((order,int(key.split("-")[1]),key))
    matches.sort()
    return dict(total=len(matches),offset=offset,
                items=[log.detail(key)|dict(key=key) for _,_,key in matches[offset:offset+20]])


def _read(log,key,period):
    if (type(key) is not str or len(key)!=2 or key[0] not in "ef" or key[1] not in "012"
            or type(period) is not int or period<0 or key not in log.slots):
        raise ValueError("Elegí una decisión registrada.")
    row = log.detail(key)
    if period>=len(row["windows"]):
        raise ValueError("Período sin evaluación.")
    w = row["windows"][period]
    shared = log.detail(f'b{row["fold"]}-{3 if key.startswith("e") else period}')
    if shared["bounds"]!=w["bounds"]:
        raise ValueError("Control y decisión fuera de calendario común.")
    return row,w|dict(inputs=shared["inputs"],benchmarks=shared["controls"])


def request(log,action,p):
    if log.events[-1]["kind"]!="completed" or p.get("id")!=log.id:
        raise ValueError("Los exteriores siguen cerrados.")
    if action=="report" and p.keys()=={"id"}:
        from .runtime import snapshot
        return snapshot(log)|log.detail("report")|dict(recipe=log.meta["recipe"], protocol=log.meta["protocol"],
                                                        identity=log.slots.get("panel",{}).get("identity",{}))
    if action=="trials" and p.keys()=={"id","fold","offset","filters","sort"}:
        return _page(log,p["fold"],p["offset"],p["filters"],p["sort"])
    row,w = _read(log,p.get("key"),p.get("period",0))
    opts = {k:v for k,v in p.items() if k not in ("id","key","period")}
    if action=="window" and not opts:
        extra = {k:w[k] for k in ("blocks","regimes") if k in w}
        for k in ("ablation","mechanism"):
            if w.get(k):
                extra[k] = {scenario:w[k][scenario]["metrics"] for scenario in ("base","adverse")}
        return _window(w)|extra|dict(rule=row["rule"])
    if action=="funded" and row["stage"]=="external" and opts.keys()<={"settings"}:
        from .economy import funded
        return funded(w["path"],**opts)
    if action=="decisions" and opts.keys()<={"kind","asset","offset"}:
        return listed(w,row["rule"],**opts)
    if action=="decision" and "index" in opts and opts.keys()<={"index","reveal"}:
        data = explain(w,row["rule"],**opts)
        veto = w["filters"][opts["index"]] if w.get("filters") else None
        if veto:
            data.update(veto=veto,proposed="cash")
        return data
    raise ValueError("Consulta desconocida.")


def write_report(files,s):
    source = s["config"]["source"]
    title = "ASD-04 · "+dict(asd04="Investigación histórica exploratoria",synthetic="Demostración sintética",
                              calibration="Calibración estadística reducida")[source]
    paragraphs = [s["explanation"],"La calibración reducida no permite confirmar una ventaja ni autoriza operar."]
    tables = []
    if source!="calibration":
        totals = s["stats"]["totals"]
        paragraphs += ["Una candidatura exploratoria completa." if s["decision"]["candidate"] else "Sin candidaturas completas.",
                       f'{s["evaluated"]} ensayos interiores, {totals["pruned"]} podas, {totals["eligible"]} elegibles.',
                       f'{totals["predictions"]} predicciones solicitadas por los interiores. '
                       f'En total se calcularon {s["counts"]["predictions"]} predicciones y {s["counts"]["fits"]} ajustes '
                       f'con {s["counts"]["hits"]} reutilizaciones de caché.',
                       "Cada cuenta virtual inicia con 10.000 USDT. El efectivo rinde cero. Los gastos ya están descontados.",
                       "Los cinco contratos son supervivientes conocidos. Se reutilizan 2021 y 2022." if source=="asd04"
                       else "Todos los precios son ficticios.",
                       "La confirmación requiere una muestra independiente y un nuevo protocolo autorizado."]
        header = ["Corte","Regla","Final","Bruto","Comisión","Spread","Deslizamiento","Funding","Neto","Adverso",
                  "Referencia","Caída","Cierres"]
        body = []
        for i,m in enumerate(s["outer"]):
            amounts = [10000*(1+m["net"]),10000*m["gross"],m["fees"],m["spread"],m["slippage"],m["funding"],
                       10000*m["net"],10000*m["adverse"],10000*m["reference"]]
            body.append([str(i+1),str(s["selected"][i] or "Efectivo"),*[f"{v:.2f}" for v in amounts],
                         f'{m["drawdown"]:.2%}',str(m["count"])])
        tables.append(("Cuentas exteriores en USDT",header,body))
        failures = [["Conjunto" if i is None else str(i+1), REASONS[k]] for i,_,k in s["decision"]["failed"]]
        if failures:
            tables.append(("Criterios incumplidos",["Corte","Motivo"],failures))
        records = [[REASONS[k],str(v),str(s["stats"]["first"].get(k,0))] for k,v in s["stats"]["reasons"].items()]
        tables.append(("Descartes interiores",["Motivo","Casos","Primer motivo"],records))
    diagnostics = [("Calibración local" if source=="calibration" else "Diagnóstico de la versión",s["calibration"])]
    if q:=s.get("supplement"):
        paragraphs.append(f'Cola sintética adicional cerrada tras {q["completed"]} de {q["limit"]} campañas. '
                          'Sus resultados no modifican la selección.')
        if q["completed"]:
            diagnostics.append(("Calibración adicional",q["aggregate"]))
    for name,aggregate in diagnostics:
        records = []
        for key,r in aggregate.items():
            a,b = r["interval"]
            records.append([SCENARIOS[key],f'{r["candidates"]}/{r["n"]}',f'{a:.2%} a {b:.2%}',f'{r["upper95"]:.2%}',
                            f'{r["cash"]}/{3*r["n"]}',f'{r["favorable"]}/{3*r["n"]}'])
        tables.append((name+" · 60 ensayos por campaña sintética",["Escenario","Candidaturas","Intervalo 95 %",
                                                                 "Superior 95 %","Efectivo","Cortes favorables"],records))
    paragraphs.append("El resumen conserva las métricas y los motivos de descarte. Para reconstruir decisiones interiores "
                      "omitidas hacen falta el código, la receta y las entradas originales verificadas.")
    footer = [f'Quant Terminal {s["version"]} · Semilla {s["config"].get("seed","por escenario")}',
              f'{s["usage"]["seconds"]:.1f} s activas · {s["usage"]["cpu"]:.1f} s de CPU',
              "Receta "+s["recipe"],"Protocolo "+s["protocol"]]
    if s.get("result_hash"):
        footer.append("Resultado "+s["result_hash"])
    md = ["# "+title,*paragraphs]
    html = ['<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width">',
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">',
            '<title>'+escape(title)+'</title><style>body{font:16px/1.55 system-ui;color:#152a32;background:#fbfcfa;'
            'margin:4% auto;padding:0 4%;max-width:78rem}h1,h2{color:#075647}div{overflow:auto}'
            'table{font-variant-numeric:tabular-nums;border-collapse:collapse;width:100%;white-space:nowrap}'
            'td,th{padding:.45rem .65rem;border-bottom:1px solid #adbdb9;text-align:right}th{background:#e0f4ee}'
            'td:first-child,th:first-child{text-align:left}footer{overflow-wrap:anywhere;margin-top:2rem}</style>',
            '<main><h1>'+escape(title)+'</h1>',*('<p>'+escape(t)+'</p>' for t in paragraphs)]
    for name,heads,rows in tables:
        md.extend(["## "+name,"\n".join("| "+" | ".join(r)+" |" for r in [heads,["---"]*len(heads),*rows])])
        html.append('<h2>'+escape(name)+'</h2><div><table><thead><tr>'+''.join('<th scope="col">'+escape(n)+'</th>'
                    for n in heads)+'</tr></thead><tbody>')
        html.extend('<tr>'+''.join('<td>'+escape(v)+'</td>' for v in row)+'</tr>' for row in rows)
        html.append('</tbody></table></div>')
    html.extend(['</main><footer>',*('<p>'+escape(v)+'</p>' for v in footer),'</footer></html>'])
    files.writestr("informe.md","\n\n".join([*md,*footer])+"\n")
    files.writestr("informe.html","\n".join(html))
