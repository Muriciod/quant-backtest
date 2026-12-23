"""Informe del diario sellado. No lee mercados, no ejecuta reglas."""
from collections import Counter, defaultdict
from hashlib import file_digest
from html import escape
import json
import shutil
from statistics import median
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

from ..adaptive.report import _Files
from ..alpha.export import _Bounded, _lines
from ..config import canonical, digest
from ..journal import Limit, _safe
from ..resources import MIB
from . import analytics, calibration34, mechanisms, plan, study
from .analytics import overlap


def adjusted(row, attempts):
    return min(1., row["p"]*attempts) if row["p"] is not None else None


def comparisons(log):
    """Contrastes solo interiores, incluidas referencias deduplicadas ya contabilizadas."""
    rows = {e["row"]["ordinal"]:e["row"] for e in log.events if "row" in e and e["row"]["phase"] == "inner"}
    by_key = {r["identity"]:r for r in rows.values()}
    def links():
        for r in rows.values():
            if r["parent"]:
                yield r, r["parent"], r["control"] or r["why"]
        for e in log.events:
            for ordinal, parent, label in e.get("duplicates", []):
                if label and ordinal in rows:
                    yield rows[ordinal], parent, label
    for r, parent, label in links():
        base = by_key.get(parent)
        if not base or base["ordinal"] == r["ordinal"]:
            continue
        def scaled(key):
            return base["rate"]-r["rate"]*base[key]/r[key] if r[key] and base[key] else None
        yield dict(parent=base["ordinal"], child=r["ordinal"], label=label, control=bool(r["control"]) or label!=r["why"],
                   activity_jaccard=overlap(base["active_days"], r["active_days"]),
                   delta=r["rate"]-base["rate"], without_cost=r["gross_rate"]-base["gross_rate"],
                   matched_frequency=scaled("count"), matched_exposure=scaled("exposure"), seconds=r["seconds"])


def exposure(rows):
    active = {r["identity"]: r for r in rows if r["count"]}
    comparison, equal = [], 0
    caps = Counter()
    for r in active.values():
        caps.update(r["binding_caps"])
        parent = active.get(r["parent"])
        if (parent and r["profile"] != parent["profile"] and not r["profile"].get("allocation")
                and not r["profile"].get("volatility")):
            comparison.append(r["rate"]-parent["rate"])
            equal += r["size_sha"] == parent["size_sha"]
    return dict(same=equal, compared=len(comparison), binding=caps,
                peak=max((r["max_exposure"] for r in active.values()), default=None),
                median_delta=median(comparison) if comparison else None)


def identity(log):
    if log.meta["config"]["source"] == "calibration":
        return "CAL-033" if study.archived(log) else "CAL-034"
    return "ASD-06" if study.archived(log) else "ASD-07"


def insights(log, inner, candidates):
    rows = {r["ordinal"]:r for r in inner}
    contrasts, features = defaultdict(list), defaultdict(list)
    seen = set()
    for pair in comparisons(log):
        if not pair["control"]:
            continue
        parent, child = pair["parent"], pair["child"]
        key = parent,child,pair["label"]
        if key in seen:
            continue
        seen.add(key)
        contrasts[pair["label"]].append(-pair["delta"])
        removed = set(rows[parent]["indicators"])-set(rows[child]["indicators"])
        added = set(rows[child]["indicators"])-set(rows[parent]["indicators"])
        if len(removed)==1 and not added and pair["label"].startswith(("sin ","trigger · ","confirm · ","setup · ")):
            features[removed.pop()].append(-pair["delta"])

    def counts(groups):
        return [dict(label=k, median=median(v), positive=sum(x>0 for x in v), count=len(v))
                for k,v in sorted(groups.items(),key=lambda pair:(-len(pair[1]),pair[0]))]

    def redundant(k):
        groups = Counter(r[k] for r in candidates if r["count"])
        return sum(n-1 for n in groups.values())

    fits = {key:sum(r.get("edge",{}).get(key,0) for r in inner)
            for key in ("fits_ok","fits_failed","predictions","opportunities","accepted","abstentions")}
    reasons = Counter(s for r in inner for s in r.get("training_reasons",[]))
    activity = []
    for style in sorted({r["style"] for r in candidates if "blocks" in r}):
        subset = [r for r in candidates if r["style"]==style]
        activity.append(dict(label=style, count=len(subset), closures=median(r["count"] for r in subset),
            exposure=median(r["exposure"] for r in subset), blocks=median(r["blocks"] for r in subset),
            signatures=len({r["signature"] for r in subset if r["count"]})))
    return dict(contrasts=counts(contrasts), increments=counts(features), fits=fits, activity=activity,
        training_reasons=reasons, causes=Counter(c for r in candidates for c in r.get("edge",{}).get("causes",[])),
        repeated_trajectories=redundant("signature"), repeated_signals=redundant("signals"),
        non_positive_gross=sum(r["gross_rate"]<=0 for r in candidates),
        batches=sum(e["kind"]=="batch_complete" for e in log.events),
        adaptive=sum(bool(r.get("generation")) for r in candidates),
        vetoed=sum(bool(r.get("exclusion")) for r in candidates),
        selection_seal=log.slots.get("selection",{}).get("seal"))


def _insights_text(info):
    lines = ["", "## Mecanismos y evidencia interior", "",
        f"{info['batches']} lotes completos y {info['adaptive']} variantes adaptativas evaluadas. "
        f"{info['simulations']} simulaciones contables completas, contando los dos escenarios de cada cargo finalizado. "
        f"{info['vetoed']} elegibles sin plaza tras aplicar diversidad y presupuesto.",
        f"Entre reglas con actividad hay {info['repeated_signals']} repeticiones de señal y "
        f"{info['repeated_trajectories']} repeticiones de trayectoria. Las firmas se incluyen en resultados.jsonl.", ""]
    if info["activity"]:
        lines.extend(["Medianas por regla. Los bloques de siete días comparten mercado y no son observaciones independientes.", "",
            "| Modalidad | Reglas | Cierres | Tiempo expuesto | Bloques | Trayectorias activas distintas |",
            "|---|---:|---:|---:|---:|---:|"])
        for r in info["activity"]:
            lines.append(f"| {r['label']} | {r['count']} | {r['closures']:g} | {r['exposure']:.2%} | {r['blocks']:g} | {r['signatures']} |")
        lines.extend(["", "Causas de descarte. Una configuración puede tener varias.", ""])
    for code,n in sorted(info["causes"].items()):
        lines.append(f"- {code} · {analytics.CAUSES[code]} · {n}")
    f = info["fits"]
    lines.extend(["", "## Entrenamiento y filtros", "",
        f"Interiores y controles · {f['fits_ok']} ajustes válidos y {f['fits_failed']} inviables, incluyendo reutilizaciones. "
        f"{f['predictions']} predicciones. Se aceptaron {f['accepted']} de {f['opportunities']} señales. "
        f"Abstenciones por barra, incluidos faltantes y umbrales · {f['abstentions']}."])
    for reason,n in info["training_reasons"].items():
        lines.append(f"- {reason} · {n} configuraciones")
    for label, key in (("Variable retirada", "increments"),("Control", "contrasts")):
        lines.extend(["", f"### {label}", "", "Mediana del neto de la propuesta menos el del comparador, en puntos porcentuales. "
            "Solo pares interiores realizados. Los contrastes comparten observaciones y pueden modificar la actividad. "
            "Una diferencia positiva es descriptiva.", ""])
        if not info[key]:
            lines.append("Sin pares completos para este contraste.")
            continue
        lines.extend([f"| {label} | Pares | Diferencia positiva | Mediana |", "|---|---:|---:|---:|"])
        for row in info[key]:
            lines.append(f"| {row['label']} | {row['count']} | {row['positive']} | {row['median']*100:+.4f} |")
    lines.extend(["", "R divide la ganancia neta por el riesgo inicial, cantidad por distancia de stop más reserva adversa de "
                  "costos y salto. MFE y MAE están en distancias iniciales. La cartera distribuye un único saldo ficticio. "
                  "El control pasivo compra una vez por tramo con el mismo límite de tamaño."])
    return lines


def _calibration_text(info,status):
    verdict = info["assessment"]
    groups = verdict["by_case"]
    lines = [f"# CAL-034 · {info['stage']}", "",
        f"Estado · {status}. Paneles completos · {verdict['done']} de {verdict['planned']}. "
        f"Se registraron {info['trials']} cargos, {info['unprocessed']} sin resultado. {info['stop']}", "",
        f"Dictamen · {verdict['status']}. Ver resumen.json para límites pareados y comparación de 12 y 20 propuestas. "
        "La evaluación reducida compara propuestas en mercados ficticios. La confirmación económica sigue pendiente.",
        "", "| Escenario | Agenda | n | Exactas | Funcionales | Candidaturas |", "|---|---|---:|---:|---:|---:|"]
    for name,group in groups.items():
        for arm,v in group["arms"].items():
            lines.append(f"| {name} | {arm} | {v['exact']['n']} | {v['exact']['k']} | {v['functional']['k']} | {v['candidate']['k']} |")
    return "\n".join(lines)


def totals(log):
    rows = study.projected_rows(log)
    attempts = sum(e["size"] for e in log.events if e["kind"] == "charge")
    calls = [e for e in log.events if e["kind"] == "consult"]
    calibration = [e["summary"] for e in log.events if "summary" in e]
    outer = [r for r in rows if r["phase"] == "outer"]
    inner = [r for r in rows if r["phase"] == "inner"]
    candidates = [r for r in inner if r["candidate"]]
    controls = sum(r["is_control"] for r in inner)
    hashes = {r["phase"][0]+str(r["ordinal"]): r["economic_sha"] for r in rows}
    specialists = sum(any(plan.specialization(r, log.meta["config"])) for r in candidates)
    axes = {}
    for key in ("style", "step", "model", "direction", "regime", "origin", "leverage", "asset", "side"):
        values = defaultdict(list)
        for r in candidates:
            if key in ("asset","side"):
                scope = r["assets"] if key=="asset" else (("long","short") if r["direction"]=="both" else [r["direction"]])
                for name in scope:
                    values[name].append(r["groups"].get(key, {}).get(name, 0)/10000)
            else:
                label = r["profile"]["leverage"] if key == "leverage" else r[key]
                values[str(label)].append(r["rate"])
        axes[key] = [dict(label=k, count=len(v), median=median(v), positive=sum(x > 0 for x in v))
                     for k,v in sorted(values.items(), key=lambda pair: -median(pair[1]))]
    title = identity(log)
    stage = log.meta["config"].get("stage","development")
    stop = log.slots.get("selection", {}).get("message", "")
    if log.events[-1]["kind"] != "completed":
        stop = log.events[-1].get("message") or "Detención del titular."
    return dict(source=log.meta["config"]["source"], study=title, stage=stage,
        simulations=2*len(rows), **insights(log, inner, candidates),
        assessment=calibration34.assess(calibration,stage) if title=="CAL-034" else None,
        status=log.events[-1]["kind"], spent=log.events[-1].get("usage", {}),
        replay=bool(log.meta.get("replay")), unprocessed=attempts-len(rows)-(calibration34.COST if title=="CAL-034" else 135)*len(calibration),
        proposals=sum(e["count"] for e in log.events if e["kind"]=="proposed"),
        duplicates=sum(len(e["duplicates"]) for e in log.events if e["kind"]=="proposed"),
        leaders=sorted(candidates, key=lambda r: -r["score"])[:10],
        trials=attempts, inner=len(inner), tested=len(candidates), controls=controls,
        dual_role=controls+len(candidates)-len(inner), exposure=exposure(inner),
        economic_sha=digest(hashes) if hashes else None, specialists=specialists,
        automatic=not log.meta["config"]["specific"] and not log.meta.get("replay") and
                  (len(log.meta["config"]["assets"]) > 1 or len(log.meta["config"]["directions"]) > 1),
        unfinished=max(0, sum(len(e.get("jobs", [])) for e in log.events)-len(inner)),
        indeterminate=sum(bool(r["indeterminate"] or r["adverse_indeterminate"]) for r in candidates),
        inactive=sum(not r["count"] for r in candidates), distinct=len({r["signature"] for r in candidates if r["count"]}),
        gross=sum(r["gross_rate"] > 0 for r in candidates), net=sum(r["rate"] > 0 for r in candidates),
        stable=sum(r["eligible"] for r in candidates), ai=sum(r["origin"] == "codex" for r in candidates),
        reasons=Counter(reason for r in candidates for reason in r["reasons"]), axes=axes,
        selected=log.slots.get("selection", {}).get("selected", []), outer=outer,
        stop=stop,
        calls=len(calls), tokens=sum(e["tokens"].get("input_tokens",0)+e["tokens"].get("output_tokens",0)
            for e in log.events if e["kind"] == "answer"), estimated=sum(e["estimate"] for e in calls),
        families=Counter(r["family"] for r in candidates), calibration=calibration, fingerprint=log.result_hash)


def markdown(info):
    status = dict(completed="completada", limited="límite alcanzado", cancelled="cancelada", failed="fallida")[info["status"]]
    if info["study"] == "CAL-034":
        return _calibration_text(info,status)
    if info["source"] == "calibration":
        lines = ["# CAL-033 · Comprobación ficticia de desarrollo", "",
                 f"Estado · {status}. Paneles completos · {len(info['calibration'])} de 18. "
                 f"Se registraron {info['trials']} cargos, {info['unprocessed']} sin resultado.", "",
                 "No se suma a la evaluación registrada. Un caso por mecanismo es insuficiente para certificar el buscador."]
        for row in info["calibration"]:
            lines.append("- "+row["case"]+" · "+", ".join(f"{arm} acierto {int(v['exact'])}, candidatura {int(v['candidate'])}"
                                                        for arm,v in row["arms"].items()))
        return "\n".join(lines)
    source = ("Futuros perpetuos reales · 2023 interior y 2024 exterior congelado" if info["source"] == "historical"
              else "Simulación ficticia · enero a marzo interior y abril exterior de 2019 sintético")
    lines = [f"# {info['study']} · Informe de investigación", "", source,
        ("Reproducción interior aislada. " if info["replay"] else "")+"Estado de cierre · "+status+".",
        info["stop"],
        f"Se registraron {info['proposals']} propuestas y {info['duplicates']} duplicados. "
        f"Quedaron {info['unprocessed']} cargos sin resultado. Los cierres parciales no promueven candidatas.",
        "", "## Balance interior", "",
        f"Se cargaron {info['trials']} ensayos. De {info['tested']} estrategias y variantes, "
        f"{info['gross']} tuvieron retorno bruto positivo, {info['net']} neto positivo y {info['stable']} superaron los filtros. "
        f"Se midieron {info['controls']} controles. {info['dual_role']} filas tienen ambos roles y se cobraron una sola vez. "
        f"Hubo {info['inactive']} reglas sin cierres y {info['distinct']} trayectorias distintas con actividad. "
        f"{info['indeterminate']} configuraciones presentaron ejecuciones indeterminadas en algún escenario. "
        f"Quedaron {info['unfinished']} propuestas únicas sin resultado interior.",
        "", "Las cifras cuentan variantes dependientes. El efectivo devuelve 0 %. No se suman saldos entre configuraciones.",
        "", "## Familias y motivos de descarte", ""]
    for values in (info["families"], info["reasons"]):
        lines.extend(f"- {k} · {n}" for k,n in values.items())
        lines.append("")
    lines.extend(["## Comparaciones interiores", "",
        "Mediana del retorno neto por configuración. Para cada activo y lado se mide su contribución al capital inicial, incluida la inactividad. "
        "La composición de cada grupo puede diferir. El apalancamiento configurado no es exposición efectiva.", ""])
    for key, label in dict(asset="Activo", side="Lado operado", direction="Dirección de la política", style="Modalidad", step="Minutos", leverage="Apalancamiento",
                           regime="Régimen", model="Modelo", origin="Origen").items():
        lines.append(f"- {label} · "+", ".join(f"{r['label']} {r['median']:.2%} (n={r['count']})" for r in info["axes"][key]))
    if info["study"]=="ASD-07":
        lines.extend(_insights_text(info))
    size = info["exposure"]
    lines.extend(["", "## Exposición y cobertura de la búsqueda", ""])
    if size["peak"] is not None:
        lines.append(f"Exposición efectiva máxima de entrada {size['peak']:.2%} del saldo. "
                     "Límites que determinaron el tamaño de las entradas · "
                     +", ".join(f"{k} {v}" for k,v in size["binding"].items())+".")
    if size["compared"]:
        lines.append(f"En {size['same']} de {size['compared']} variantes de margen y apalancamiento con actividad "
                     f"las cantidades y entradas fueron idénticas a las de la base. Mediana de la diferencia de retorno "
                     f"neto frente a la base {100*size['median_delta']:.4f} puntos porcentuales.")
    else:
        lines.append("Sin pares activos suficientes para comparar el cambio de perfil de margen.")
    if info["automatic"]:
        lines.append(f"Variantes de especialización por símbolo o lado evaluadas · {info['specialists']}. "
                     "El presupuesto puede interrumpir la agenda antes de llegar a todos los especialistas.")
    lines.extend(["", "## Primeras por criterio interior", ""])
    for row in info["leaders"]:
        lines.append(f"- #{row['ordinal']} · {row['family']} · {row['style']} · {row['step']} min · {row['model']} · "
                     f"neto {row['rate']:.2%}, adverso {row['stress']:.2%}, caída {row['drawdown']:.2%} · "
                     +(", ".join(row["reasons"]) or "supera filtros interiores"))
    lines.extend(["", "Ver resultados.csv y estrategias.jsonl para las reglas y motivos individuales. "
                  "En contrastes.jsonl, delta es hijo menos padre. Las columnas matched comparan el padre frente "
                  "al hijo escalado a igual número de cierres o tiempo expuesto. Son diagnósticos contables. "
                  "activity_jaccard mide la intersección dividida por la unión de días, símbolos y lados con entradas. "
                  "Una coincidencia alta no significa que los precios de ejecución hayan sido los mismos.",
                  "", "## Exterior", ""])
    lines.append(f"Políticas congeladas · {len(info['selected'])}. Evaluadas · {len(info['outer'])}. "
                 f"Con filtros superados · {sum(r['eligible'] for r in info['outer'])}.")
    if not info["outer"]:
        lines.append("Sin resultados exteriores. No se evaluaron descartes para completar el informe.")
    for row in info["outer"]:
        label = ("candidata exploratoria pendiente de confirmación" if info["status"] == "completed" else "cierre incompleto") if row["eligible"] else ", ".join(row["reasons"])
        lines.append(f"- #{row['ordinal']} · neto {row['rate']:.2%}, adverso {row['stress']:.2%}, {row['count']} cierres · {label}")
    lines.extend(["", "## Asistencia y límites", "",
        f"{info['ai']} propuestas asistidas evaluadas, {info['calls']} consultas. Tokens observados {info['tokens']}, "
        f"estimación de entrada {info['estimated']}. La cuota restante no se deduce del recuento.",
        "", ("Muestra reutilizada, incluido 2024 en ASD-06. " if info["source"]=="historical" else "Ejercicio artificial. ")
        +"Sin confirmación independiente. CAL-032 desfavorable y pilotos reducidos posteriores. "
        "Margen, liquidación, orden intravela y marca del funding son aproximaciones. Scalping solo en ficticios. "
        "Intervalos descriptivos por bloques de siete días y ajuste Bonferroni por todos los intentos. "
        "Sin intervalos fiables con pocos bloques. Los análisis de sensibilidad no modifican el ranking.",
        "", "Huella económica sin duraciones `"+(info["economic_sha"] or "sin resultados")+"`.",
        "Huella de detalles incluidos los tiempos `"+info["fingerprint"]+"`."])
    return "\n".join(lines)


def public_rule(rule):
    # Conservar condiciones ejecutables sin textos personales ni identificadores arbitrarios.
    if rule["origin"] == "local":
        return rule
    return rule | dict(id="privada", name="Regla privada", hypothesis="Reservada", refutation="Reservada",
                       limitations="Reservadas", rationale="Reservada")


def safe_row(row, attempts):
    public = row if row["origin"] == "local" else row | dict(name="Regla privada")
    return public | dict(p_adjusted=adjusted(row, attempts))


def csv_rows(rows, attempts):
    yield "\ufeffordinal,fase,familia,paso_min,direccion,modelo,apalancamiento,bruto,neto,adverso,drawdown,cierres,elegible,p_ajustada,motivos,rol_principal_interior,control,exposicion_efectiva,exposicion_maxima,ejecuciones_dudosas_base,ejecuciones_dudosas_adversas,sha_economica\r\n"
    for r in rows:
        fields = [r[k] for k in ("ordinal", "phase", "family", "step", "direction", "model")]
        fields += [r["profile"]["leverage"], r["gross_rate"], r["rate"], r["stress"], r["drawdown"],
                   r["count"], r["eligible"], adjusted(r, attempts), " | ".join(r["reasons"]), r["candidate"] and r["phase"]=="inner",
                   r["is_control"], r["effective_exposure"], r["max_exposure"], r["indeterminate"],
                   r["adverse_indeterminate"], r["economic_sha"]]
        yield ",".join("" if v is None else str(v) for v in fields)+"\r\n"


def verify(path):
    with ZipFile(_safe(path)) as z:
        names = z.namelist()
        if len(set(names)) != len(names) or "SHA256SUMS" not in names:
            raise ValueError("Inventario del ZIP inválido.")
        expected = set(names)-{"SHA256SUMS"}
        for line in z.read("SHA256SUMS").decode("ascii").splitlines():
            checksum, name = line.split("  ",1)
            if name not in expected:
                raise ValueError("Miembro no previsto.")
            expected.remove(name)
            with z.open(name) as f:
                if file_digest(f, "sha256").hexdigest() != checksum:
                    raise ValueError("Archivo de informe alterado.")
        if expected:
            raise ValueError("Faltan huellas de exportación.")
        return json.loads(z.read("manifest.json"))


def export(log, full=False):
    if log.events[-1]["kind"] not in ("completed","limited","cancelled","failed") or type(full) is not bool:
        raise ValueError("Esperá el cierre antes de exportar.")
    summary = totals(log)
    title = summary["study"]
    tag = digest([log.head, log.result_hash])[:16]
    family = f"{title}-{tag}-"
    folder = log.path.parent
    name = family+("privado" if full else "resumen")
    manifest = dict(study=title, version=log.meta["version"], revision=log.meta["revision"], hash=log.result_hash, full=full, tag=tag,
                    protocol=log.meta["protocol"], data=log.meta["manifest"], timezone="UTC", units="USDT, fracción, ms")
    for prior in folder.glob(name+"-*.zip"):
        with _safe(prior).open("rb") as f:
            if prior.stem != name+"-"+file_digest(f, "sha256").hexdigest()[:16] or verify(prior) != manifest:
                raise ValueError("Paquete anterior alterado.")
        return prior
    remaining = log.quota-log.path.stat().st_size-sum(p.stat().st_size for p in folder.glob(family+"*"))
    room = min(remaining, shutil.disk_usage(folder).free-study.RESERVE*MIB)
    if room < MIB//4:
        raise Limit("Presupuesto insuficiente para exportar.")
    partial = folder/(family+uuid4().hex+".part")
    rows = study.projected_rows(log)
    count = summary["trials"]
    if not full:
        for key in ("outer", "leaders"):
            summary[key] = [safe_row(r, count) for r in summary[key]]
    md = markdown(summary)
    def proposals():
        for e in log.events:
            for ordinal, job in e.get("jobs", []):
                yield canonical(dict(ordinal=ordinal, **(job | dict(rule=job["rule"] if full else public_rule(job["rule"])))))+"\n"
    def hypotheses():
        shared = {n for e in log.events for n,_,label in e.get("duplicates",[]) if not label}
        for e in log.events:
            for ordinal, job in e.get("jobs",[]):
                if job["control"] and ordinal not in shared:
                    continue
                r = job["rule"] if full else public_rule(job["rule"])
                yield canonical(dict(ordinal=ordinal, parent=job["parent"], reason=job["why"],
                    family=r["id"], entry=[r["long"],r["short"]], risk_bp=r["risk_bp"],
                    horizon_minutes=r["hold"]*r["step"], origin=r["origin"], hypothesis=r["hypothesis"],
                    limitations=r["limitations"], refutation=r["refutation"], rationale=r["rationale"]))+"\n"
    try:
        with partial.open("xb") as stream:
            with ZipFile(_Bounded(stream, folder, room, reserve_mib=study.RESERVE), "w", ZIP_DEFLATED, compresslevel=4) as archive:
                files = _Files(archive)
                files.writestr("manifest.json", canonical(manifest))
                files.writestr("informe.md", md)
                files.writestr("informe.html", '<!doctype html><html lang="es"><meta charset="utf-8"><title>Quant Terminal</title>'
                    '<style>body{font:17px/1.6 system-ui;max-width:900px;margin:5vh auto;padding:20px;white-space:pre-wrap}'
                    '</style><body>'+escape(md)+'</body></html>')
                files.writestr("resumen.json", canonical(summary))
                config = {k:v for k,v in log.meta["config"].items() if k != "rules"}
                if not full:
                    config.pop("model")
                files.writestr("configuracion.json", canonical(config))
                if not study.archived(log):
                    files.writestr("protocolo.md", study.registered(log.meta["config"]))
                    files.writestr("datos.json", canonical(dict(source=summary["source"], manifest=log.meta["manifest"],
                        interior="2023" if summary["source"]=="historical" else None,
                        registries=mechanisms.CATALOG if title=="ASD-07" else None, protocol=log.meta["protocol"],
                        signature=log.meta["signature"], seal=summary["selection_seal"])))
                    _lines(files, "hipotesis.jsonl", hypotheses())
                    if title=="ASD-07":
                        files.writestr("seleccion.json", canonical(log.slots.get("selection",{})))
                    if full:
                        files.writestr("privado.json",canonical(log.meta))
                        _lines(files,"eventos.jsonl",(canonical(e)+"\n" for e in log.events))
                _lines(files, "contrastes.jsonl", (canonical(r)+"\n" for r in comparisons(log)))
                _lines(files, "resultados.csv", csv_rows(rows, count))
                _lines(files, "estrategias.jsonl", proposals())
                _lines(files, "resultados.jsonl", (canonical(r if full else safe_row(r, count))+"\n" for r in rows))
                _lines(files, "registro.jsonl", (canonical({k:v for k,v in e.items() if k not in
                    ("meta","row","jobs","message","summary")})+"\n" for e in log.events))
                for key, e in log.slots.items():
                    if "sha" in e and (full or key.startswith("o")):
                        files.writestr("detalle/"+key+".json", canonical(log.detail(key)))
                archive.writestr("SHA256SUMS","".join(files.checksums))
        if verify(partial) != manifest:
            raise ValueError("No coincide la exportación.")
        with partial.open("rb") as f:
            target = folder/(name+"-"+file_digest(f, "sha256").hexdigest()[:16]+".zip")
        return partial.rename(target)
    finally:
        partial.unlink(missing_ok=True)
