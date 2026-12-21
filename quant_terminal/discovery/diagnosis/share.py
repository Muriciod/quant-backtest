"""Informes transportables sin nombres de usuario, rutas ni identificadores del diario."""
from hashlib import file_digest, sha256
import json
import shutil
from uuid import uuid4
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile

from ..adaptive.report import _Files
from ..alpha.export import _Bounded, _lines
from ..config import canonical, digest
from ..journal import Journal, Limit, ids, location, _safe
from ..resources import MIB
from . import HERE, contract as c
from .audit import KNOWN
from .engine import REFERENCE, VARIANT

RESULTS = HERE.parents[2]/"results"/"discovery-0.32.0"
AUDIT_SHA = "3fe58aadda73e9f78cffb1c9f442ea081011512fe3499d14af2cf16b29a61cf2"
ASD_PROTOCOL_SHA = "22df6b2a5f3108db5ea439d460a9a611a4a4706eaaea3c1297c6be13b61b7bf0"
PILOT_SHA = "07646c6e8d4dfbd5c6a548c82342c84d9235303b0ceab64b0d499863b631791a"
EXAMPLES_SHA = "734300856170d74948f3558b61ad3b713a4ecd18901287eb8cff133a195c1f19"


def verified(name,expected):
    path = RESULTS/(name+".json")
    if not path.is_file() or path.stat().st_size>32*MIB:
        raise ValueError("Falta evidencia de CAL-032 o su tamaño es inválido.")
    raw = path.read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise ValueError("Evidencia de CAL-032 alterada.")
    return json.loads(raw)


def archive():
    data = verified("audit",AUDIT_SHA)
    if data["result_hash"]!=KNOWN:
        raise ValueError("Huella histórica incorrecta.")
    return data


def _sha(path):
    with _safe(path).open("rb") as f:
        return file_digest(f,"sha256").hexdigest()


def published():
    from . import statistics
    c.read_recipe()
    data,samples = verified("pilot",PILOT_SHA),verified("examples",EXAMPLES_SHA)
    rows = data["records"]
    if (data["recipe"]!=c.RECIPE_SHA or data["protocol"]!=c.PROTOCOL
            or data["config"]!=c.experiment({},"pilot")
            or data["result_hash"]!=digest({f"p{i}":r["sha"] for i,r in enumerate(rows)})
            or data["decision"]!=statistics.assess("pilot",rows) or not data["decision"]["complete"]
            or set(samples)!={str(i) for i in examples(rows)}
            or any(digest(sample)!=rows[int(i)]["sha"] for i,sample in samples.items())):
        raise ValueError("No concilian la decisión, los ejemplos y el piloto.")
    return data,samples


def _pilot_file(profile):
    folder = profile.parent/"qa-cal032"/"pilot"/"diagnosis"
    found = ids(folder)
    return Journal(folder,found[0]) if len(found)==1 else None


def pilot_summary(profile):
    data,samples = published()
    log = _pilot_file(profile)
    full = bool(log and log.path.stat().st_size==data["metrics"]["bytes"]
                and _sha(log.path)==data["database_sha256"])
    result = report(data)
    if not full:
        result["examples"] = [e for e in result["examples"] if str(e["index"]) in samples]
    return result | dict(full=full)


def _local(profile,data):
    log = _pilot_file(profile)
    if (not log or log.path.stat().st_size!=data["metrics"]["bytes"]
            or _sha(log.path)!=data["database_sha256"]):
        raise ValueError("Esta opción requiere el diario original verificado del piloto.")
    return log


def sample(profile,index):
    data,samples = published()
    if type(index) is not int or not 0<=index<len(data["records"]):
        raise ValueError("Par fuera del plan.")
    if str(index) in samples:
        return samples[str(index)]
    original = _local(profile,data)
    log = Journal.load(original.path.parent,original.id)
    detail = log.detail(f"p{index}")
    if digest(detail)!=data["records"][index]["sha"]:
        raise ValueError("El ejemplo no coincide con su huella publicada.")
    return detail


def export_pilot(profile,folder,full,notify):
    data,samples = published()
    log = None
    if full:
        from ..alpha.runtime import _check
        original = _local(profile,data)
        log = Journal.load(original.path.parent,original.id,verify=True)
        _check(log,c)
        if any(data[k]!=value for k,value in package(log).items()):
            raise ValueError("El diario local no corresponde al piloto publicado.")
    return export(folder,data,samples,notify,log)


def _verify_zip(path,manifest):
    names = {"resumen.md","decision.json","manifest.json","configuracion.json","protocolo.md"}
    if manifest["study"]=="ASD-05":
        names.update(("auditoria.json","cierres-por-corte.csv"))
    else:
        names.update(("receta.json","referencia.json","escenarios.csv","pares.csv","ejemplos.json",
                      "ASD-05/grammar.json","ASD-05/margin.json","ASD-05/recipe.json"))
        if manifest["full"]:
            names.update(("lotes.jsonl","controles.jsonl","despachos.jsonl"))
    try:
        with ZipFile(path) as z:
            if (len(z.infolist())!=len(names)+1 or set(z.namelist())!=names|{"SHA256SUMS"}
                    or sum(i.file_size for i in z.infolist())>4096*MIB
                    or z.getinfo("SHA256SUMS").file_size>4096 or z.getinfo("manifest.json").file_size>4096
                    or z.read("manifest.json")!=canonical(manifest).encode()):
                raise ValueError("El ZIP no corresponde al resultado solicitado.")
            for line in z.read("SHA256SUMS").decode("ascii").splitlines():
                expected,key = line.split("  ",1)
                names.remove(key)
                with z.open(key) as stream:
                    if file_digest(stream,"sha256").hexdigest()!=expected:
                        raise ValueError("Falló la verificación de un archivo del ZIP.")
            if names:
                raise ValueError("Faltan sumas en la exportación.")
    except (BadZipFile,KeyError,RuntimeError,EOFError) as exc:
        raise ValueError("Exportación dañada.") from exc


def _zip(folder,manifest,allowance,writer):
    location(folder).mkdir(exist_ok=True,parents=True)
    family = manifest["study"]+"-"+manifest["tag"]
    key = family+("-completo-" if manifest["full"] else "-resumen-")
    outputs = list(folder.glob(key+"*.zip"))
    if outputs:
        output = outputs[0]
        checksum = _sha(output)
        if len(outputs)!=1 or output.name!=key+checksum[:24]+".zip":
            raise ValueError("La exportación existente está alterada o duplicada.")
        _verify_zip(output,manifest)
    else:
        allowance -= sum(_safe(p).stat().st_size for p in folder.glob(family+"*"))
        allowance = min(allowance,shutil.disk_usage(folder).free-8192*MIB)
        if allowance<128*1024:
            raise Limit("Espacio insuficiente para exportar sin consumir la reserva.")
        partial = folder/(key+uuid4().hex[:12]+".part")
        with partial.open("xb") as stream:
            try:
                with ZipFile(_Bounded(stream,folder,allowance),"w",ZIP_DEFLATED,compresslevel=6) as z:
                    files = _Files(z)
                    writer(files)
                    files.writestr("manifest.json",canonical(manifest))
                    z.writestr("SHA256SUMS","".join(files.checksums))
                stream.close()
                _verify_zip(partial,manifest)
                checksum = _sha(partial)
                output = folder/(key+checksum[:24]+".zip")
                partial.rename(output)
            except BaseException:
                stream.close()
                partial.unlink(missing_ok=True)
                raise
    return dict(path=str(output),bytes=output.stat().st_size,result_hash=manifest["result_hash"],sha256=checksum)


def export_audit(folder,data):
    c.verify_reference()
    protocol = (c.PROTOCOL_PATH.parent/"protocolo-asd-05.md").read_bytes()
    if sha256(protocol).hexdigest()!=ASD_PROTOCOL_SHA:
        raise ValueError("Cambió el protocolo de ASD-05.")
    def write(files):
        stats, totals, decision = data["stats"],data["totals"],data["decision"]
        text = (f"# Auditoría ASD-05 · {data['source']}\n\n"
                f"{stats['done']} ensayos y {stats['eligible']} elegibles. {totals['count']} cierres. "
                f"Bruto {float(totals['gross']):.6f} y neto {float(totals['net']):.6f} USDT. "
                f"Media de tres cuentas separadas de 10.000 USDT {decision['mean']:.5%}.\n\n"
                f"Error máximo {data['max_error']} USDT, tolerancia {data['tolerance']}. "
                "Solo registros existentes. No se reconstruyen oportunidades históricas por dirección.\n")
        files.writestr("resumen.md",text)
        files.writestr("decision.json",canonical(decision))
        files.writestr("auditoria.json",canonical(data))
        files.writestr("configuracion.json",(HERE.parent/"multi"/"recipe.json").read_bytes())
        files.writestr("protocolo.md",protocol)
        csv = ["corte,elegida,familia,modelo,interior,neto,adverso,long,short,exposicion_maxima\n"]
        for k,f in enumerate(data["folds"],1):
            r = f["rule"] or {}
            inner = f["inner"] or {}
            csv.append(f"{k},{inner.get('key','')},{r.get('family','')},{r.get('model','')},"
                       f"{inner.get('net','')},{f['net']},{f['stress']},{f['sides'].get('long',0)},"
                       f"{f['sides'].get('short',0)},{f['exposure']}\n")
        files.writestr("cierres-por-corte.csv","".join(csv))
    manifest = dict(study="ASD-05",tag=digest(data)[:16],result_hash=data["result_hash"],full=False,
                    source=data["source"],currency="USDT",rates="fracción",timezone="UTC")
    return _zip(folder,manifest,16*MIB,write)


def _cases(data):
    yield "escenario,variable,motor,k,n,tasa,ic95_inf,ic95_sup,cert_inf,cert_sup,candidaturas,mecanismos,efectivo_cortes\n"
    for case,row in data["by_case"].items():
        for engine,field in ((REFERENCE,"old"),(VARIANT,"new")):
            x = row[field]
            low,high = x["ci"] or ("","")
            lower,upper = x["limits"] or ("","")
            yield (f"{case},{row['field']},{engine},{x['k']},{x['n']},{x['rate'] if x['n'] else ''},"
                   f"{low},{high},{lower},{upper},{x['candidate']['k']},{x['mechanism']['k']},{x['cash']}\n")


def _pairs(rows):
    yield ("par,escenario,nivel,mercado,investigador,oraculo,causal,motor,ensayos,propuestas,elegibles,podas,"
           "coincidencias,mecanismo,candidatura,exito,inyectada,efectivo_cortes,sello,sha256\n")
    for row in rows:
        for v in (REFERENCE,VARIANT):
            a = row["engines"][v]
            fields = [row[k] for k in ("index","case","tier","market","research","oracle","viable")]
            fields += [v]+[a[k] for k in ("done","proposed","eligible","pruned","matches","mechanism",
                                          "candidate","success","injected","cash")]
            fields += [row["frozen"],row["sha"]]
            yield ",".join("" if item is None else str(item) for item in fields)+"\n"


def _summary(result):
    def percent(x):
        return f"{x:.2%}".replace(".",",")

    def interval(values):
        return " a ".join(map(percent,values)) if values else "Sin intervalo"

    lines = ["# CAL-032 · Diagnóstico del investigador", "",
             f"Resultado {result['status']}. {result['done']}/{result['planned']} pares ficticios.",
             "Cada par compara los dos buscadores en el mismo panel. No habilita históricos ni operaciones.", "",
             "| Grupo | 0.31.0 | 0.32.0 | Diferencia pareada | IC 95 % |", "|---|---:|---:|---:|---|"]
    for name,title in (("strong","Recuperación"),("null","Falsas candidaturas")):
        g = result["groups"][name]
        if g["new"]["n"]:
            a,b = g["old"],g["new"]
            lines.append(f"| {title} | {a['k']}/{a['n']} | {b['k']}/{b['n']} | "
                         f"{percent(g['paired']['delta'])} | {interval(g['paired']['ci'])} |")
    lines.extend(["","## Controles principales","",
                  "Cada campaña reducida usa 60 ensayos por motor. En señales fuertes se exige el mecanismo "
                  "en los tres cortes y la candidatura exterior. En nulos se cuenta cada falsa candidatura. "
                  "Los límites simultáneos deciden por escenario. Una comprobación breve solo prueba la instalación.",
                  "", "| Caso | Variable | 0.31.0 | 0.32.0 | Límites 0.32.0 | Regla causal viable |",
                  "|---|---|---:|---:|---|---:|"])
    for case in c.RECIPE["strong"]+c.RECIPE["nulls"]:
        r = result["by_case"][case]
        a,b,v = r["old"],r["new"],r["viable"]
        if b["n"]:
            target = "detección ≥ 80 %" if case in c.RECIPE["strong"] else "falsos ≤ 5 %"
            viable = f"{v['k']}/{v['n']}" if v["n"] else "No aplica"
            lines.append(f"| {case} | {target} | {a['k']}/{a['n']} | {b['k']}/{b['n']} | "
                         f"{interval(b['limits'])} | {viable} |")
    lines.extend(["", "## Límites", ""]+["- "+text for text in result["reasons"]])
    lines.extend(["", "## Cómo verificar", "",
                  "Contrastar SHA256SUMS y la huella de la receta. Las tasas son fracciones, los tiempos UTC "
                  "son segundos desde Unix y el score está en pb. Los intervalos marginales y límites "
                  "simultáneos figuran en escenarios.csv. La pareja es la unidad experimental. "
                  "El archivo ejemplos.json contiene el primer par de cada escenario y escala, incluidos "
                  "los vetos y las trazas de muestra. La inyección no aporta descubrimientos."])
    return "\n".join(lines)+"\n"


def examples(rows):
    first = {}
    for row in rows:
        first.setdefault((row["case"],row["tier"]),row["index"])
    return list(first.values())


def report(data):
    return data["decision"] | dict(result_hash=data["result_hash"],metrics=data["metrics"],
        examples=[{k:r[k] for k in ("index","case","tier")} for r in data["records"]])


def package(log):
    from .runner import records, verify
    if log.events[-1]["kind"]!="completed":
        raise ValueError("Solo se publican campañas finalizadas.")
    c.read_recipe()
    assessment = verify(log)
    rows = records(log)
    end = log.events[-1]
    search_cpu = {version:sum(e["stats"]["cpu"] for e in log.events
                             if e["kind"]=="telemetry" and e["task"][1]==arm)
                  for arm,version in enumerate((REFERENCE,VARIANT))}
    return dict(decision=assessment,records=rows,result_hash=end["fingerprint"],config=log.meta["config"],
                recipe=c.RECIPE_SHA,protocol=c.PROTOCOL,metrics={k:end["usage"][k] for k in ("peak","seconds","cpu")} |
                dict(search_cpu=search_cpu,bytes=log.path.stat().st_size,events=len(log.events),charges=sum(
                    e["record"]["size"] for e in log.events if e["kind"]=="charge")))


def export_session(log,full,notify):
    data = package(log)
    samples = {str(i):log.detail(f"p{i}") for i in examples(data["records"])}
    return export(log.path.parent,data,samples,notify,log if full else None)


def export(folder,data,samples,notify,log=None):
    c.read_recipe()
    full = log is not None
    batches = [e for e in log.events if e["kind"]=="batch"] if full else []
    rows = data["records"]
    total = 3+(len(rows)+len(batches) if full else 0)
    manifest = dict(study="CAL-032",tag=digest(data)[:16],full=full,result_hash=data["result_hash"],
                    protocol=c.PROTOCOL,recipe=c.RECIPE_SHA,timezone="UTC",rate="fracción",score="pb")
    notify(0,total)

    def blocks():
        for i,e in enumerate(sorted(batches,key=lambda x:x["key"])):
            yield canonical(dict(batch=e["key"],sha=e["sha"],trials=log.detail(e["key"])))+"\n"
            notify(3+i,total)

    def controls():
        for i in range(len(rows)):
            yield canonical(dict(index=i,control=log.detail(f"p{i}")))+"\n"
            notify(3+len(batches)+i,total)

    def write(files):
        files.writestr("resumen.md",_summary(data["decision"]))
        files.writestr("decision.json",canonical(data["decision"]))
        files.writestr("configuracion.json",canonical({k:v for k,v in data.items() if k not in ("records","decision")}))
        files.writestr("protocolo.md",c.PROTOCOL_PATH.read_bytes())
        files.writestr("receta.json",(HERE/"recipe.json").read_bytes())
        files.writestr("referencia.json",(HERE/"reference.json").read_bytes())
        for name in ("grammar","margin","recipe"):
            files.writestr(f"ASD-05/{name}.json",(HERE.parent/"multi"/(name+".json")).read_bytes())
        notify(1,total)
        _lines(files,"escenarios.csv",_cases(data["decision"]))
        _lines(files,"pares.csv",_pairs(rows))
        files.writestr("ejemplos.json",canonical(samples))
        notify(2,total)
        if full:
            _lines(files,"lotes.jsonl",blocks())
            _lines(files,"controles.jsonl",controls())
            _lines(files,"despachos.jsonl",(canonical(dict(task=e["task"],record=e["record"]))+"\n"
                                           for e in log.events if e["kind"]=="charge"))
    allowance = data["config"]["quota"]*MIB-data["metrics"]["bytes"]
    result = _zip(folder,manifest,allowance,write)
    notify(total,total)
    return result
