"""Auditoría sin acceso a originales ni cálculo de retornos de estrategias descartadas."""
from collections import Counter, defaultdict
from contextlib import closing
import csv
from decimal import Decimal as D, DecimalException, localcontext
from hashlib import file_digest
from io import TextIOWrapper
import json
from math import isclose
import re
import sqlite3
from statistics import fmean, pstdev
from zipfile import BadZipFile, ZipFile

from ..config import digest
from ..journal import Journal, _check_files, _decode, _safe
from ..multi import contract as c
from ..multi.margin import FLOWS
from ..resources import MIB

KNOWN = "890f5566428cd2b7491389a4839b30537893ab8157d2e5b4c4a1a66548cc6919"
TOL = D("1e-16")
COLUMNS = ("seq", "slot", "event", "payload", "hash")


def require(condition, issue):
    if not condition:
        raise ValueError("Auditoría bloqueada. " + issue)


def _hash(path):
    with _safe(path).open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def flows(t, rule):
    """Cuenta base independiente. Fills con fricción incluida y flujos por separado."""
    q, a, b = map(D, (t["qty"], t["entry_ref"], t["exit_ref"]))
    require(q and min(a, b) > 0 and t["entry"]-t["signal"] == rule["step"]*60
            and t["entry"] < t["exit"], "Cantidad, precios o reloj incompatibles.")
    half, slip = (2, 3) if rule["step"] < 60 else (1, 1)
    sign = 1 if q > 0 else -1
    entry, out = a*(10000+sign*(half+slip))/10000, b*(10000-sign*(half+slip))/10000
    leverage = int(re.search(r"\d+$", rule["profile"])[0])
    checks = dict(entry_fill=entry, exit_fill=out, initial_margin=abs(q)*entry/leverage,
                  entry_fee=abs(q)*entry/2000, exit_fee=abs(q)*out/2000)
    funding, at, error = D(0), t["entry"]*1000, D(0)
    for payment in t["payments"]:
        require(at < payment["at_ms"] <= t["exit"]*1000, "Funding fuera de la posición.")
        at = payment["at_ms"]
        cash = -q*D(payment["rate"])*D(payment["mark"])
        error = max(error, abs(cash-D(payment["cash"])))
        funding += cash
    fees = checks["entry_fee"] + checks["exit_fee"]
    penalty = abs(q)*out/100 if t["reason"] == "liquidación" else D(0)
    parts = dict(gross=q*(b-a), fees=fees, spread=abs(q)*(a+b)*half/10000,
                 slippage=abs(q)*(a+b)*slip/10000, liquidation_fee=penalty, funding=funding,
                 net=q*(out-entry)+funding-fees-penalty)
    error = max(error, *(abs(D(t[k])-v) for k, v in (checks | parts).items()))
    require(error <= TOL, "No concilian los flujos de un cierre.")
    return parts, error


def _parts(row):
    periods = row["periods"]
    base, adverse = [[w[k]["net"]*10000 for w in periods] for k in ("base", "adverse")]
    dd = max(w[k]["drawdown_capital"] for w in periods for k in ("base", "adverse"))
    parts = dict(floor=min(fmean(base), fmean(adverse)), dd=-2500*dd,
                 dispersion=-.50*pstdev(base), complexity=-.10*row["rule"]["complexity"])
    require(all(isclose(v, row["parts"][k], abs_tol=1e-10) for k, v in parts.items())
            and isclose(sum(parts.values()), row["score"], abs_tol=1e-10),
            "Puntuación interior inconsistente.")
    return parts


def _account(trades, metrics, rule):
    totals = Counter(dict.fromkeys(FLOWS, D(0)))
    reasons, sides, last = Counter(), Counter(), {}
    maximum = D(0)
    for t in trades:
        asset = t["asset"]
        require(last.get(asset, 0) <= t["entry"], "Posiciones solapadas.")
        last[asset] = t["exit"]
        parts, error = flows(t, rule)
        totals.update(parts)
        maximum = max(maximum, error)
        sides["long" if D(t["qty"]) > 0 else "short"] += 1
        sides["wins" if parts["net"] > 0 else "losses" if parts["net"] < 0 else "flat"] += 1
        reasons[t["reason"]] += 1
    require(len(trades) == metrics["count"] and all(sides[k] == metrics[k] for k in ("long", "short")),
            "Discrepancia de cierres.")
    maximum = max(maximum, abs(D(metrics["capital_end_usdt"])-10000-totals["net"]),
                  *(abs(v-D(metrics[k+"_usdt"])) for k, v in totals.items()))
    require(maximum <= TOL, "La cuenta no concilia.")
    return totals, sides, reasons, maximum


def _compact(path, sid, head, identity, report, trials, fills):
    files = {"report.json", "manifest.json", "summary.csv", "informe.md",
             *(k+".json" for k in c.HASHES), *(f"trades/e{i}.json" for i in range(3))}
    signature = _hash(path)
    require(path.name == f"{sid}.report.{signature[:24]}.zip", "SHA físico del ZIP incorrecto.")
    with ZipFile(path) as z:
        require(len(z.infolist()) == len(files)+1 and set(z.namelist()) == files | {"SHA256SUMS"}
                and all(i.file_size <= 64*MIB for i in z.infolist())
                and z.getinfo("SHA256SUMS").file_size < 4096, "ZIP incompleto o con entradas ajenas.")
        sums = {}
        for line in z.read("SHA256SUMS").decode("ascii").splitlines():
            expected, name = line.split("  ", 1)
            require(name in files and name not in sums, "Índice de archivos incorrecto.")
            with z.open(name) as stream:
                sums[name] = file_digest(stream, "sha256").hexdigest()
            require(sums[name] == expected, "SHA256SUMS inconsistente.")
        require(sums.keys() == files and all(sums[k+".json"] == h for k, h in c.HASHES.items()),
                "Falta una suma o cambió la receta.")
        manifest = json.loads(z.read("manifest.json"))
        require(manifest["id"] == sid and manifest["chain"] == head and manifest["full"] is False
                and manifest["result_hash"] == report["result_hash"] and manifest["inputs"] == identity
                and manifest["evidence"] == c.EVIDENCE and digest(report) == sums["report.json"],
                "Manifiesto o informe ajeno al diario.")
        for i, trades in enumerate(fills):
            require(digest(trades) == sums[f"trades/e{i}.json"], "Cierres ajenos al informe.")
        with z.open("summary.csv") as stream:
            for row in csv.DictReader(TextIOWrapper(stream, encoding="utf-8", newline="")):
                key = row["key"]
                require(trials.pop(key, None) == (row["rule"], row["eligible"], row["selected"]),
                        "Ensayo ausente o incompatible en el resumen.")
        require(not trials, "Resumen incompleto.")
    return signature

def _interior(row, groups, signatures, eligible, reasons, first_veto):
    rule = row["rule"]
    confirm = len(rule["confirm"])
    pair = rule["meta"] == "pair"
    specialist = rule["asset"] != "all"
    values = dict(step=rule["step"], model=rule["model"], confirm=confirm, meta=rule["meta"],
                  scope="specialist" if specialist else "all", side=rule["side"],
                  context=rule["context"], family=rule["family"],
                  branches="mixed" if specialist and pair else "local" if specialist else "global")
    if rule["family"] == "vwap" and "rsi" in rule["confirm"]:
        values["combination"] = "vwap_rsi"
    if rule["side"] == "both":
        values["both"] = rule["model"]
        if rule["model"] == "boost":
            values["boost_both"] = rule["meta"]
            if not pair:
                values["boost_window"] = f'{row["fold"]}-{rule["step"]}-{rule["horizon"]}'
    metrics = [w["base"] for w in row["periods"]]
    n = sum(m["count"] for m in metrics)
    shorts = sum(m["short"] for m in metrics)
    details = dict(trials=1, eligible=int(row["eligible"]), pruned=int(row["pruned"]),
                   windows=len(metrics), days=sum(m["days"] for m in metrics),
                   opportunities=sum(w["info"]["opportunities"] for w in row["periods"]),
                   approved=sum(w["info"]["funnel"]["selected"] for w in row["periods"]),
                   short=shorts, long=n-shorts, with_short=int(shorts > 0),
                   long_only=int(n > 0 and not shorts), empty=int(n == 0))
    for field, value in values.items():
        groups[field][str(value)].update(details)
    sig = row["signature"]
    active = any(w[k]["count"] for w in row["periods"] for k in ("base", "adverse"))
    signatures["active" if active else "empty"][sig] += 1
    reasons.update(row["reasons"])
    if row["reasons"]:
        first_veto[row["reasons"][0]] += 1
    if row["eligible"]:
        eligible[sig] += 1


def _archive_calibration(row, index, table):
    seed, i = divmod(index, len(c.SCENARIOS))
    require(row["scenario"] == c.SCENARIOS[i] and row["seed"] == c.CAL["supplement"]+seed
            and len(row["diagnostics"]) == 3 and row["oracle"] ==
            all(min(w.values()) > 0 for w in row["oracle_net"]), "Calibración ajena a su agenda.")
    group = table[row["scenario"]]
    group.update(n=1, candidates=int(row["candidate"]), oracle=int(row["oracle"]), cash=row["cash"])
    for d in row["diagnostics"]:
        require(d["trials"] == 20, "Cambió el tamaño de un corte.")
        group.update({k: d[k] for k in ("trials", "proposals", "proposed", "pruned", "eligible")})
        # De los 12 iniciales solo EMA (ordinal 6) puede repetir ancla. El primer impar posterior es 13.
        parent = d["pruned"] < (1 if row["scenario"] == "partial" else 12)
        attempts = sum(1 for i in range(13, d["proposals"], 2) if not 28 <= i < 38)
        group.update(complete=d["proposed"]-d["pruned"], mutations=attempts if parent else 0,
                     unresolved_folds=int(not parent), max_proposals=0)
        group["max_proposals"] = max(group["max_proposals"], d["proposals"])


def _scan(db, sid, progress):
    require(tuple(r[1] for r in db.execute("PRAGMA table_info(events)")) == COLUMNS,
            "Esquema de diario desconocido.")
    last = db.execute("SELECT seq,event FROM events ORDER BY seq DESC LIMIT 1").fetchone()
    require(last and json.loads(last[1])["kind"] == "completed", "La campaña no está finalizada.")
    n = last[0]
    require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite no supera integridad.")
    chain, hashes, pending, selected, trials, numbers = sid, {}, {}, [], {}, set()
    stats, reasons, eligible, first_veto = Counter(), Counter(), Counter(), Counter()
    signatures = {"active": Counter(), "empty": Counter()}
    groups = defaultdict(lambda: defaultdict(Counter))
    table, supplement = defaultdict(Counter), 0
    meta, identity, stored = None, None, None
    chosen, ext, chunks, batch = {}, {}, {}, {}
    best, frozen = [None]*3, False
    for idx, (seq, key, raw, payload, head) in enumerate(db.execute(
            "SELECT seq,slot,event,payload,hash FROM events ORDER BY seq"), 1):
        e = json.loads(raw)
        kind = e["kind"]
        require(idx == seq == e["seq"] and key == e.get("key") and head == digest([chain, e])
                and (not key or re.fullmatch("[a-z0-9-]{1,24}", key)), "Cadena de eventos dañada.")
        chain = head
        if seq == 1:
            require(kind == "created", "Cabecera desconocida.")
            meta = e["meta"]
            spec = meta["config"]
            require(meta["schema"] == 1 and meta["version"] == "0.31.0"
                    and meta["protocol"] == c.PROTOCOL and meta["recipe"] == c.RECIPE_SHA
                    and meta["signature"] == digest(spec) and spec == c.experiment(spec, spec["preset"])
                    and spec["source"] in ("asd05", "synthetic"), "Contrato de diario incompatible.")
            if spec["source"] == "asd05":
                require(json.loads(last[1])["fingerprint"] == KNOWN, "Huella distinta a la primaria autorizada.")
        if progress and seq % 2000 == 0:
            progress(seq, n)
        row = _decode(payload, e["sha"]) if "sha" in e else None
        require((payload is None) == ("sha" not in e), "Carga sin huella.")
        if kind in ("finished", "proposed", "selected"):
            hashes[key] = e.get("sha") or digest(e["rule"])
        if kind == "prepared":
            identity = e["identity"]
            require(identity["recipe"] == c.RECIPE_SHA and identity["config"] == spec, "Panel ajeno a la receta.")
        elif kind == "queued":
            pending.clear()
        elif kind == "training":
            require(e["trial"] not in pending and (e["stage"] == "external") == frozen,
                    "Despacho fuera de secuencia.")
            pending[e["trial"]] = e["task_sha"]
        elif kind == "proposed":
            require(not batch and not frozen and e["count"] == len(row["rules"])+len(row["duplicates"]),
                    "Lote inconsistente.")
            stats["proposed"] += e["count"]
            batch = {f'i{e["fold"]}-{item["ordinal"]}': digest(item["rule"]) for item in row["rules"]}
        elif kind == "finished":
            require(pending.pop(key, None) == e["task_sha"], "Ensayo sin despacho.")
            f = row["fold"]
            if rank := e["rank"]:
                number = digest(row["rule"])
                require(batch.pop(key, None) == number == rank["number"]
                        and all(rank[k] == row[k] for k in ("signature", "eligible", "pruned", "reasons")),
                        "Configuración o contadores incompatibles.")
                numbers.add(number)
                trials[key] = (number, str(rank["eligible"]))
                stats.update(done=1, pruned=int(rank["pruned"]), eligible=int(rank["eligible"]))
                _interior(row, groups, signatures, eligible, reasons, first_veto)
                if row["eligible"]:
                    order = -row["score"], row["rule"]["complexity"], int(key.split("-")[1])
                    if not best[f] or order < best[f][0]:
                        best[f] = (order, key, row)
            elif key == f"f{f}":
                chosen[f] = row
            elif key == f"e{f}":
                require(frozen and row["rule"] == selected[f]["rule"], "Elección no congelada.")
                ext[f] = row
        elif kind == "selected":
            f = e["fold"]
            require(not batch and len(selected) == f and not frozen and
                    (e["trial"], e["rule"]) == ((best[f][1], best[f][2]["rule"]) if best[f] else (None, None)),
                    "Selección distinta al máximo elegible.")
            selected.append(e)
        elif kind == "frozen":
            require(len(selected) == 3 and not frozen and e["choices"] == digest([s["rule"] for s in selected])
                    and e["total"] == stats["done"] == meta["budget"]["trials"], "Congelación incompleta.")
            frozen = True
        elif kind == "fills" and key.startswith("e") and "-base-" in key:
            chunks[key] = row
        elif kind == "supplement_done":
            _archive_calibration(row, supplement, table)
            supplement += 1
        elif kind == "report":
            stored = row
        elif kind == "completed":
            require(seq == n and frozen and not pending and len(ext) == 3 and digest(hashes) == e["fingerprint"],
                    "Huella de resultados o finalización incorrecta.")
    stats["unique"] = len(numbers)
    stats["signatures"] = sum(map(len, signatures.values()))
    require(stored and all(stored["stats"][k] == v for k, v in stats.items()) and
            reasons == stored["stats"]["veto"] and table.keys() == stored["calibration"].keys(),
            "Recuentos incompatibles con el informe.")
    for case, counts in table.items():
        a = stored["calibration"][case]
        require(all(a[k] == counts[k] for k in ("candidates", "oracle", "cash", "n"))
                and all(a["diagnostics"][k] == counts[k] for k in ("proposed", "pruned", "eligible")),
                "Agregados de calibración incorrectos.")
    ids = {s["trial"] for s in selected}
    for key, entry in trials.items():
        trials[key] = (*entry, str(key in ids))
    public = c.verified(c.RESULTS/"calibration.json", c.EVIDENCE["calibration"])["aggregate"]
    report = stored | dict(id=sid, usage=e["usage"], match=e["match"], result_hash=e["fingerprint"],
                           publication_qa=public, **{k: meta[k] for k in
                           ("config", "budget", "recipe", "protocol", "version", "parent")})
    stats.update(eligible_signatures=len(eligible), largest_group=max(eligible.values(), default=0),
                 empty=sum(signatures["empty"].values()), empty_signatures=len(signatures["empty"]),
                 active_signatures=len(signatures["active"]), events=n)
    result = dict(stats=stats, source=spec["source"], groups=groups, reasons=reasons, first_veto=first_veto,
                  calibration=table,
                  decision=stored["decision"], active_s=e["usage"]["seconds"], result_hash=e["fingerprint"],
                  chain=chain, **_folds(best, chosen, ext, chunks, stored))
    return result, identity, report, trials

def _folds(best, chosen, ext, chunks, stored):
    amounts, counts = Counter(), Counter()
    fills, folds = [], []
    error = D(0)
    for i, winner in enumerate(best):
        row = ext[i]
        w, rule = row["window"], row["rule"]
        d = w["base_detail"]
        if "trades" in d:
            trades = d["trades"]
        else:
            trades = []
            for key in sorted(d["chunks"], key=lambda k: int(k.split("-")[-1])):
                require(digest(chunks[key]) == d["chunks"][key], "Tramo de cierres inconsistente.")
                trades.extend(chunks[key])
        fills.append(trades)
        recorded = stored["folds"][i]
        require(recorded["fold"] == i and recorded["window"]["base"] == w["base"]
                and recorded["rule"] == rule and recorded["selected"] == (winner[1] if winner else None),
                "Exterior incompatible con el resumen.")
        cash, sides, exits, delta = _account(trades, w["base"], rule)
        amounts.update(cash)
        counts.update(sides)
        counts["count"] += len(trades)
        error = max(delta, error)
        inner = None
        if winner:
            _, key, r = winner
            require(all(chosen[i][k] == v for k, v in r.items()), "Reconstrucción interior inconsistente.")
            base = [p["base"] for p in r["periods"]]
            inner = dict(key=key, score=r["score"], parts=_parts(r), net=r["net"], stress=r["stress"],
                         long=sum(m["long"] for m in base), short=sum(m["short"] for m in base),
                         days=sum(m["days"] for m in base), required=r["required"],
                         funnel=sum((Counter(p["info"]["funnel"]) for p in r["periods"]), Counter()))
        folds.append(dict(rule=rule, inner=inner, trades=len(trades), exits=exits, sides=sides,
                          net=row["net"], stress=row["stress"], free=w["free"]["net"],
                          exposure=w["base"]["max_exposure"], reasons=row["reasons"],
                          exposure_hours=sum(t["exit"]-t["entry"] for t in trades)/3600,
                          liquidated=[t["asset"] for t in trades if t["reason"] == "liquidación"],
                          ambiguous=sum(t["ambiguous"] for t in trades), funnel=w["info"].get("funnel"),
                          veto=w["base_veto"], costs={k:str(v) for k, v in cash.items()}))
    require(isclose(stored["decision"]["mean"], float(amounts["net"]/30000), abs_tol=1e-14),
            "Media de cuentas incompatible.")
    return dict(folds=folds, totals=dict(counts) | {k: str(v) for k, v in amounts.items()},
                max_error=str(error), tolerance=str(TOL), fills=fills)


def audit(root, sid, progress=None):
    """Una única vista de lectura. El lector no migra, escribe ni descomprime archivos a disco."""
    path = Journal(root, sid).path
    _check_files(path)
    require(path.is_file(), "No se encontró el diario.")
    before = _hash(path)
    try:
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db, localcontext() as ctx:
            ctx.prec = 48
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            result, identity, report, trials = _scan(db, sid, progress)
            paths = list(root.glob(sid+".report.*.zip"))
            require(len(paths) == 1, "Se necesita un único ZIP compacto de la campaña.")
            archive = _compact(paths[0], sid, result["chain"], identity, report, trials, result.pop("fills"))
            require(before == _hash(path), "Cambió el archivo durante la lectura.")
    except (sqlite3.Error, OSError, BadZipFile, DecimalException, TypeError, KeyError, IndexError,
            RuntimeError, OverflowError, AttributeError, csv.Error, EOFError) as exc:
        raise ValueError("Auditoría bloqueada. Diario o ZIP incompleto o corrupto.") from exc
    return result | dict(database_sha256=before, archive_sha256=archive)
