"""Lectura de diarios completos. Mantiene separados el corte, la regla y la cuenta."""
from collections import Counter
from contextlib import closing
import csv
from decimal import Decimal
from hashlib import sha256
from html import escape
from io import StringIO

from ..config import canonical, digest
from ..futures.account import ESTIMATE, ROUNDTRIP
from ..futures.funded import diagnose
from ..futures.report import _utc, _window
from ..journal import Journal, Limit, acquire
from ..resources import MIB
from . import campaign
from .contract import ASSETS, PROTOCOL, RECIPE, RECIPE_SHA
from .runner import _difference, checkpoint
from .runtime import snapshot

WHY = dict(risk="Límite de riesgo",count="Faltaron cierres",days="Faltaron días",
           concentration="Concentración de ganancias",score="Puntaje insuficiente",
           net="Neto no positivo",excess="Sin ventaja frente a referencia",outscored="Otra regla fue preferida",
           adverse="Estrés insuficiente")
OUTCOME = dict(cash="La selección dejó las tres cuentas en efectivo.",
               candidate="El procedimiento superó los tres cortes y el criterio de estrés.",
               insufficient="El promedio fue positivo, pero faltó cumplir al menos una condición.",
               loss="El promedio neto fue negativo.",flat="El promedio neto fue cero.")


def statistics(rows,selected):
    reasons,first = Counter(),Counter()
    winners = 0
    for r in rows:
        failed = list(dict.fromkeys(x[2] for x in r["reasons"]))
        if not failed and r["eligible"]:
            if selected[r["fold"]]==r["rule"]["number"]:
                winners += 1
            else:
                failed = ["outscored"]
        reasons.update(failed)
        first.update(failed[:1])
    scores = [r["score"] for r in rows if r["score"] is not None]
    return dict(reasons=dict(reasons),first=dict(first),scores=scores,
                funnel=[len(rows),len(scores),sum(r["eligible"] for r in rows),winners],
                families=dict(Counter(r["rule"]["family"] for r in rows)),
                clocks=dict(Counter(str(r["rule"]["step"]) for r in rows)),
                exits=dict(Counter(r["rule"]["exit"] for r in rows)),
                positive=sum(r["metrics"]["net"]>0 for r in rows),
                gross_positive=sum(r["metrics"]["gross"]>0 for r in rows))


def overview(log):
    data = campaign.results(log)
    rows = [e["row"]|{"key":k} for k,e in log.slots.items()
            if e["kind"]=="finished" and e["stage"]!="control"]
    rows.sort(key=lambda r:(r["fold"],r["stage"]=="external",(r["rule"] or {}).get("ordinal",0)))
    inside = [r for r in rows if r["stage"]=="internal"]
    stats = statistics(inside,data["selected"])
    proposals = [e for e in log.events if e["kind"]=="proposed"]
    units = sum(r["periods"] for r in inside)
    counts = dict(inside=units,base=units+3,adverse=units+3,controls=48,diagnostic=6,
                  proposals=sum(len(e["rules"]) for e in proposals),duplicates=0,invalid=0,
                  batches=len(proposals),attempts=sum(e["kind"]=="training" for e in log.events))
    report = snapshot(log)|data
    report.update(rows=rows,stats=stats,counts=counts,why=WHY,identity=log.slots["panel"]["identity"],
                  recipe=RECIPE_SHA,protocol=PROTOCOL,chain=log.head,difference=log.events[-1]["difference"],
                  explanation=OUTCOME[data["decision"]["outcome"]])
    return report


def _time(w,rule,index):
    step = rule["step"] if rule else 1
    return w["curve"][0][0]+(index//len(ASSETS)+1)*step*3600


def listed(w,rule,kind="all",asset=None,offset=0):
    names = w["inputs"]["symbols"]
    if (kind not in ("all","trade","cash") or type(offset) is not int or offset<0 or
            asset is not None and asset not in names):
        raise ValueError("Filtro de decisiones inválido.")
    items = []
    count = 0
    for i,code in enumerate(w["decisions"]):
        name = names[i%len(names)]
        if (asset and asset!=name or kind!="all" and (kind=="trade")!=(type(code) is int)):
            continue
        if offset<=count<offset+40:
            items.append(dict(index=i,asset=name,signal=_time(w,rule,i)))
        count += 1
    return dict(items=items,total=count,offset=offset)


def explain(w,rule,index,reveal=False):
    if type(index) is not int or not 0<=index<len(w["decisions"]) or type(reveal) is not bool:
        raise ValueError("Revisá el índice y el permiso de revelación.")
    source = w["inputs"]
    row,j = divmod(index,len(ASSETS))
    step = rule["step"] if rule else 1
    i = (row+1)*step-1
    at = _time(w,rule,index)
    pred = w["forecast"][index] if rule else None
    code = w["decisions"][index]
    closes = source["close"][j]
    chart = [[at+(k-23)*3600,float(v)] for k,v in enumerate(closes[i+1:i+25])]
    view = dict(index=index,rule=rule,forecast_bp=pred,signal=at,asset=source["symbols"][j],chart=chart,
                quote=source["quote"][j][i],proposed="cash",estimate_bp=ESTIMATE,features={},
                threshold=None,long_bp=None,short_bp=None,rms_limit=None,
                veto=code if code in ("efectivo","empate","margen","liquidez") else None)
    if rule:
        cols = source["features"][f'{step}-{rule["lookback"]}']
        view.update(long_bp=pred-ROUNDTRIP,short_bp=-pred-ROUNDTRIP,threshold=rule["threshold"],
                    rms_limit=w["fit"].get("rms_limit"),
                    features={k:cols[k][row][j] for k in [*rule["columns"],"atr"]})
        if abs(pred)-ROUNDTRIP>rule["threshold"]:
            view["proposed"] = "long" if pred>0 else "short"
    if not reveal:
        return view
    trade = w["trades"][code] if type(code) is int else None
    a = i+RECIPE["entry"]
    b = a+((trade["exit"]-trade["entry"])//3600 if trade else rule["horizon"] if rule else 4)
    entry,end = source["open"][j][a],source["open"][j][b]
    result = dict(entry=entry,exit=end,hours=b-a,movement_bp=10000*(float(end)/float(entry)-1))
    chart.append([at+3600,float(entry)])
    chart.extend([[at+(k-i)*3600,float(closes[k+24])] for k in range(a,b-1)])
    chart.append([at+(b-i-1)*3600,float(trade["exit_ref"] if trade else end)])
    if trade:
        if trade["signal"]!=at or trade["asset"]!=view["asset"] or trade["entry_ref"]!=entry:
            raise ValueError("La operación no corresponde a la decisión.")
        sign = 1 if Decimal(trade["qty"])>0 else -1
        prices = [p for name in ("high","low") for p in source[name][j][a:b]]
        moves = [sign*10000*(float(p)/float(entry)-1) for p in prices]
        result.update(mfe_bp=max([0,*moves]),mae_bp=min([0,*moves]))
    return view | dict(outcome=result,trade=trade,veto=None if trade else code)


def samples(log):
    # Orden del protocolo, independiente de la velocidad y del importe del resultado.
    slots = [k for k,e in log.slots.items() if e["kind"]=="finished" and e["stage"]!="control"]
    order = sorted(slots,key=lambda k:(k[0]!="e",log.slots[k]["fold"],
                                       (log.slots[k]["row"]["rule"] or {}).get("ordinal",0)))
    chosen = {}
    for key in order:
        for period,w in enumerate(log.detail(key)["windows"]):
            for index,code in enumerate(w["decisions"]):
                if type(code) is int:
                    amount = Decimal(w["trades"][code]["net"])
                    if not amount:
                        continue
                    kind = "win" if amount>0 else "loss"
                else:
                    kind = "cash"
                chosen.setdefault(kind,dict(key=key,period=period,index=index))
                if len(chosen)==3:
                    return list(chosen.values())
    return list(chosen.values())


def read_window(log,key,period):
    if (type(key) is not str or type(period) is not int or period<0
            or log.slots.get(key,{}).get("stage") not in ("external","internal")):
        raise ValueError("Elegí un período de la campaña.")
    row = log.detail(key)
    if period>=len(row["windows"]):
        raise ValueError("La regla no llegó a este período.")
    w = row["windows"][period]
    seq = 3 if row["stage"]=="external" else period
    shared = log.detail(f'b{row["fold"]}-{seq}')
    if shared["bounds"]!=w["bounds"]:
        raise ValueError("Las referencias no comparten el calendario.")
    return row,w|dict(inputs=shared["inputs"],benchmarks=shared["controls"])


def request(log,action,p):
    if log.events[-1]["kind"]!="completed":
        raise ValueError("Resultados protegidos.")
    if p.keys()=={"id"}:
        if action=="report":
            return overview(log)
        if action=="samples":
            return samples(log)
        if action=="export":
            with closing(acquire(log.path.parent.parent)):
                checked = Journal.load(log.path.parent,log.id,verify=True)
                if checked.head!=log.head:
                    raise ValueError("El diario cambió durante la comprobación.")
                result = checked.export()
                return result | dict(result_hash=log.events[-1]["fingerprint"])
    options = {k:v for k,v in p.items() if k not in ("id","key","period")}
    row,w = read_window(log,p.get("key"),p.get("period",0))
    if action=="window" and not options:
        return _window(w)|dict(rule=row["rule"])
    if action=="funded" and row["stage"]=="external" and options.keys()<={"settings"}:
        return diagnose(w["path"],**options)
    if action=="decisions" and options.keys()<={"kind","asset","offset"}:
        return listed(w,row["rule"],**options)
    if action=="decision" and "index" in options and options.keys()<={"index","reveal"}:
        return explain(w,row["rule"],**options)
    raise ValueError("Consulta de campaña incompleta.")


def trades_csv(archive,key,row):
    buf = StringIO()
    writer = csv.writer(buf)
    columns = ["asset","qty","entry_ref","entry_fill","exit_ref","exit_fill","risk_usdt","stop","target",
               "gross","fees","spread","slippage","funding","net","reason","ambiguous"]
    writer.writerow(["period","signal_utc","entry_utc","exit_utc",
                     *(k+"_usdt" if k in columns[9:15] else k for k in columns)])
    for i,w in enumerate(row["windows"]):
        for t in w["trades"]:
            writer.writerow([i+1,_utc(t["signal"]),_utc(t["entry"]),_utc(t["exit"]),*(t[k] for k in columns)])
    archive.writestr(f"trades/{key}.csv",buf.getvalue().encode("utf-8-sig"))


def _summary(archive,s):
    historical = s["config"]["source"]=="asd03"
    title = "ASD-03 · "+("Investigación histórica 2021–2022" if historical else "Demostración ficticia")
    lines = [s["explanation"],
             f'Terminada en {s["usage"]["seconds"]:.1f} s de trabajo activo y {s["usage"]["cpu"]:.1f} s de CPU.',
             f'{s["evaluated"]} ensayos interiores, {s["unique"]} reglas distintas, {s["pruned"]} podas, '
             f'{s["fits"]} ajustes y {s["simulations"]} simulaciones. Se exploraron {len(s["stats"]["families"])} familias.',
             "Cada cuenta reinicia con 10.000 USDT. Referencia direccional de una hora. El efectivo rinde cero.",
             "Exploración con ejecución supuesta y calibración inconclusa. La confirmación independiente sigue cerrada.",
             "La evaluación histórica reutiliza fechas estudiadas." if historical else "Estos precios se generaron por simulación."]
    if s["match"] is not None:
        lines.append("Réplica idéntica." if s["match"] else "Diferencia en la réplica desde "+s["difference"]+".")
    header = ["Corte","Elección","Final","Neto","Gastos","Funding","Referencia","Adverso","Caída","Cierres"]
    body = []
    for i,m in enumerate(s["outer"]):
        body.append([str(i+1),str(s["selected"][i] or "Efectivo"),f'{float(m["capital_end_usdt"]):.2f}',
                     f'{float(m["net_usdt"]):.2f}',f'{10000*m["costs"]:.2f}',f'{m["funding"]:.2f}',
                     f'{10000*m["reference"]:.2f}',f'{10000*m["adverse"]:.2f}',f'{100*m["drawdown"]:.2f} %',str(m["count"])])
    filters = [[WHY[k],str(v),str(s["stats"]["first"].get(k,0))] for k,v in s["stats"]["reasons"].items()]
    tables = [("Evaluación exterior en USDT",header,body),
              (f'Validación interior sobre {s["evaluated"]} ensayos',["Filtro","Superpuestos","Primer veto"],filters)]
    footer = [f'Versión {s["version"]} · Semilla {s["config"]["seed"]}',"Protocolo "+s["protocol"],
              "Receta "+s["recipe"],"Huella del resultado "+s["result_hash"]]
    md = ["# "+title,*lines]
    html = ['<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width">',
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'">',
            '<title>'+escape(title)+'</title><style>body{font:16px/1.6 system-ui;color:#162525;background:#fbfcfa;'
            'margin:4% auto;padding:0 4%;max-width:72rem}h1,h2{color:#075647}div{overflow:auto}'
            'table{font-variant-numeric:tabular-nums;border-collapse:collapse;width:100%;white-space:nowrap}'
            'td,th{padding:.45rem .65rem;border-bottom:1px solid #adbdb9;text-align:right}th{background:#e0f4ee}'
            'td:first-child,th:first-child{text-align:left}footer{overflow-wrap:anywhere;margin-top:2rem}</style>',
            '<main><h1>'+escape(title)+'</h1>',*('<p>'+escape(t)+'</p>' for t in lines)]
    for name,names,records in tables:
        md.extend(["## "+name,"\n".join("| "+" | ".join(r)+" |" for r in [names,["---"]*len(names),*records])])
        html.append('<h2>'+escape(name)+'</h2><div><table><thead><tr>'+''.join('<th scope="col">'+escape(n)+'</th>'
                    for n in names)+'</tr></thead><tbody>')
        html.extend('<tr>'+''.join('<td>'+escape(v)+'</td>' for v in row)+'</tr>' for row in records)
        html.append('</tbody></table></div>')
    html.extend(['</main><footer>',*('<p>'+escape(v)+'</p>' for v in footer),'</footer></html>'])
    archive.writestr("informe.md","\n\n".join([*md,*footer])+"\n")
    archive.writestr("informe.html","\n".join(html))


class _Files:
    """Huellas de los bytes exportados, sin volver a leer el diario ni el ZIP."""
    def __init__(self,archive):
        self.archive = archive
        self.checksums = []

    def writestr(self,name,body):
        raw = body.encode("utf-8") if isinstance(body,str) else body
        self.archive.writestr(name,raw)
        self.checksums.append(f"{sha256(raw).hexdigest()}  {name}\n")


def export(log,archive,stream,allowance):
    last = log.events[-1]
    if (last["kind"]!="completed" or not checkpoint(log)
            or any(last[k]!=v for k,v in _difference(log).items())):
        raise ValueError("No se pudo verificar la búsqueda completa.")
    data = overview(log)
    files = _Files(archive)
    _summary(files,data)
    manifest = dict(versions=data["identity"]["versions"],inputs=data["identity"]["hashes"],
                    recipe=RECIPE,protocol=PROTOCOL,recipe_sha256=RECIPE_SHA,timezone="UTC",
                    units=dict(net="fracción de 10000 USDT",gross="fracción de 10000 USDT",costs="fracción de 10000 USDT",
                               reference="fracción de 10000 USDT",excess="fracción de 10000 USDT",funding="USDT",
                               score="pb de capital",turnover="nominal ejecutado / 10000 USDT",
                               drawdown="fracción del máximo",qty="contratos lineales con signo",time="segundos Unix UTC"),
                    note="Importes exactos en cadenas de decimales. CSV de operaciones base. "
                         "Detalle por clave en JSON. Los enteros de decisions indexan trades desde cero. "
                         "El orden es tiempo y luego símbolo de receta. Los precios originales se conservan aparte.",
                    integrity="SHA256SUMS cubre cada archivo exportado salvo el propio índice. "
                              "En audit.json, export_chain parte del ID de report.json y encadena SHA-256 "
                              "sobre [huella anterior, evento exportado] en JSON UTF-8 compacto de claves ordenadas. "
                              "chain, hashes y las columnas sha256 corresponden al diario original, que incluye "
                              "los identificadores de proceso y las entradas privadas de los controles.")
    if data["config"]["source"]=="asd03":
        from .inputs import evidence
        manifest["historical"] = evidence()
    files.writestr("manifest.json",canonical(manifest))
    files.writestr("report.json",canonical(data))
    events = [{k:v for k,v in e.items() if k not in ("pid","pids","birth","token")} for e in log.events]
    chain = log.id
    for event in events:
        chain = digest([chain,event])
    files.writestr("audit.json",canonical(dict(events=events,hashes=campaign.fingerprints(log),
                                               chain=log.head,export_chain=chain)))
    buf = StringIO()
    writer = csv.writer(buf)
    fields = ["gross_usdt","fees_usdt","spread_usdt","slippage_usdt","funding_usdt","net_usdt",
              "capital_end_usdt","count","drawdown","exposure","turnover"]
    writer.writerow(["key","fold","period","stage","number","family","step_h","model","state","score_bp",
                     "reasons","from_utc","to_utc",*fields,"adverse_net_usdt","reference_net_usdt","sha256"])
    controls = {}
    for key,event in log.slots.items():
        if event["kind"]!="finished":
            continue
        if stream.tell()+64*MIB>allowance:
            raise Limit("El informe excede el espacio reservado para exportar.")
        row = log.detail(key)
        if event["stage"]=="control":
            row.pop("inputs")
            controls[key] = row["controls"]["reference"]["base"]["metrics"]["net_usdt"]
        else:
            rule = row["rule"] or {}
            for i,w in enumerate(row["windows"]):
                control = f'b{row["fold"]}-{3 if row["stage"]=="external" else i}'
                writer.writerow([key,row["fold"]+1,i+1,row["stage"],rule.get("number"),rule.get("family"),
                                 rule.get("step"),rule.get("model"),row["state"],row["score"],
                                 " | ".join(x[2] for x in row["reasons"]),_utc(w["curve"][0][0]),
                                 _utc(w["curve"][-1][0]),*(w["metrics"][k] for k in fields),
                                 w["stress"]["metrics"]["net_usdt"],controls[control],event["sha"]])
            trades_csv(files,key,row)
        files.writestr("detail/"+key+".json",canonical(row))
    files.writestr("summary.csv",buf.getvalue().encode("utf-8-sig"))
    archive.writestr("SHA256SUMS","".join(files.checksums))
