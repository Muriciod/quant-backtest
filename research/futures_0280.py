"""Calibración registrada de ASD-02. El generador no acepta una fuente histórica."""
import argparse
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from hashlib import sha256
import json
from math import sqrt
import multiprocessing as mp
from pathlib import Path
import shutil
from statistics import fmean, stdev
from time import monotonic
import zlib

import psutil

from quant_terminal.discovery.config import canonical, digest
from quant_terminal.discovery.futures.contract import BUDGET, PROTOCOL, RECIPE, RECIPE_SHA, SCENARIOS
from quant_terminal.discovery.journal import location
from quant_terminal.discovery.resources import MIB, hardware
from quant_terminal.discovery.workers import initialize
from .audit_discovery_0270 import require
from .audit_futures_0280 import check_row, recount
from .discovery_0270 import wilson

CAL = RECIPE["calibration"]
DESIGN = tuple((s, CAL["first_seed"]+i) for i in range(CAL["seeds"]) for s in SCENARIOS)
CPU = BUDGET["calibration_cpu_s"]
DISK = BUDGET["calibration_mib"]*MIB
SLOT = 10*MIB


def _utc():
    return datetime.now(UTC).isoformat()


def trajectory(scenario, seed, path=None):
    from quant_terminal.discovery.futures.panel import prepare
    from quant_terminal.discovery.futures.search import RULES, internal, select, external, decision
    p = prepare(dict(source="perpetual", assets=CAL["assets"], scenario=scenario, seed=seed), None)
    fingerprints, cuts, tally, outside = {}, [], Counter(), []
    used = 0

    def record(kind, key, data):
        nonlocal used
        if path:
            line = canonical(dict(kind=kind, key=key, at=_utc(), **data)).encode()+b"\n"
            used += len(line)
            if used > SLOT:
                raise ValueError("Sin cuota para el siguiente registro.")
            with (path/"events.jsonl").open("ab") as f:
                f.write(line)

    def run(key, fold, rule, method):
        nonlocal used
        record("start", key, {"rule": rule})
        row = method(p, fold, rule)
        raw = canonical(row).encode()
        fingerprints[key] = sha256(raw).hexdigest()
        if path:
            compressed = zlib.compress(raw, 5)
            used += len(compressed)
            if used > SLOT:
                raise ValueError("Sin cuota para un ensayo.")
            with (path/(key+".z")).open("xb") as f:
                f.write(compressed)
        tally.update(check_row(p, row))
        record("checked", key, {"sha": fingerprints[key]})
        return row

    for fold in range(3):
        trials = []
        for r in RULES:
            row = run(f'i{fold}-{r["number"]}', fold, r, internal)
            trials.append(row | {"windows": [{"metrics":w["metrics"]} for w in row["windows"]]})
        rule = select(trials)
        require(rule == recount(trials), "la elección previa")
        record("selected", f"s{fold}", {"rule":rule, "sha":digest(rule)})
        row = run(f"e{fold}", fold, rule, external)
        w = row["windows"][0]
        btc = sum((Decimal(t["net"]) for t in w["trades"] if t["asset"] == "BTCUSDT"), Decimal(0))
        result = {k:v for k,v in row.items() if k != "windows"}
        outside.append(result)
        cuts.append(dict(fold=fold, chosen=rule["number"] if rule else None, btc_usdt=str(btc),
                         interior=trials, outside=result))
    return dict(scenario=scenario, seed=seed, hashes=p.hashes, trials=fingerprints, cuts=cuts, tally=dict(tally),
                decision=decision(outside))


def inspect_path(study):
    require(len(study["cuts"]) == 3 and len(study["trials"]) == 51, "el tamaño de la trayectoria")
    chosen, success, false_partial, stress = [], [], False, []
    for fold, cut in enumerate(study["cuts"]):
        winner = recount(cut["interior"])
        row = cut["outside"]
        require(cut["fold"] == fold == row["fold"] and (winner["number"] if winner else None) == cut["chosen"]
                and winner == row["rule"], "el ordinal elegido")
        m = row["metrics"]
        ok = (m["net"] > 0 and m["net"] > m["reference"] and m["count"] >= 6 and m["days"] >= 3
              and not m["risk"] and (m["concentration"] or 0) <= .60)
        require(ok == row["passes"], "el resultado exterior")
        success.append(ok)
        chosen.append(cut["chosen"])
        stress.append(m["adverse"])
        if study["scenario"] == "partial" and ok and Decimal(cut["btc_usdt"]) <= 0:
            false_partial = True
    candidate = all(success) and fmean(stress) > 0
    require(candidate == study["decision"]["candidate"], "el dictamen global")
    return dict(scenario=study["scenario"], seed=study["seed"], choices=sum(c is not None for c in chosen),
                stable=bool(chosen[0] and len(set(chosen)) == 1), any=any(success), candidate=candidate,
                false_partial=false_partial)


def summary(paths):
    n = len(paths)
    if not paths or len({p["scenario"] for p in paths}) != 1 or len({p["seed"] for p in paths}) != n:
        raise ValueError("Trayectorias repetidas, ausentes o mezcladas.")
    name = paths[0]["scenario"]
    shares = [(3-p["choices"])/3 for p in paths]
    result = dict(scenario=name, paths=n, cash_cuts=sum(3-p["choices"] for p in paths),
                  cash_fraction=fmean(shares), cash_se=stdev(shares)/sqrt(n) if n > 1 else None)
    for k in ("any", "candidate", "stable", "false_partial"):
        if k == "false_partial" and name != "partial":
            continue
        hits = sum(p[k] for p in paths)
        f = hits/n
        result[k] = dict(hits=hits, rate=f, se=sqrt(f*(1-f)/n), ci95=wilson(hits,n))
    return result


def _evaluate(name, seed, path):
    try:
        report = trajectory(name, seed, path)
        compressed = zlib.compress(canonical(report).encode(), 5)
        if len(compressed) > MIB:
            raise ValueError("El índice supera la reserva por trayectoria.")
        with (path/"study.z").open("xb") as f:
            f.write(compressed)
        return sha256(compressed).hexdigest(), None
    except Exception as exc:
        return None, f"{type(exc).__name__} {str(exc)[:200]}"


def inspect(root, checksums):
    rows, tally = [], Counter()
    for name, seed in DESIGN:
        key = f"{name}-{seed}"
        path = root/key
        data = (path/"study.z").read_bytes()
        require(checksums[key] == sha256(data).hexdigest(), "la huella de la trayectoria")
        study = json.loads(zlib.decompress(data))
        require((study["scenario"], study["seed"]) == (name,seed), "la identidad")
        events = [json.loads(s) for s in (path/"events.jsonl").read_text(encoding="utf8").splitlines()]
        require(len(events) == 105, "el diario sintético")
        for fold in range(3):
            keys = [f"i{fold}-{i}" for i in range(1,17)] + [f"e{fold}"]
            for j, trial in enumerate(keys):
                if j == 16:
                    e = events[35*fold+32]
                    rule = study["cuts"][fold]["outside"]["rule"]
                    require(e["kind"] == "selected" and e["sha"] == digest(rule), "el compromiso")
                i = 35*fold+2*j+int(j == 16)
                a,b = events[i:i+2]
                raw = zlib.decompress((path/(trial+".z")).read_bytes())
                require(a["key"] == trial == b["key"] and a["kind"] == "start" and b["kind"] == "checked"
                        and sha256(raw).hexdigest() == study["trials"][trial] == b["sha"], "el ensayo")
        rows.append(inspect_path(study))
        tally.update(study["tally"])
    return [summary([r for r in rows if r["scenario"] == name]) for name in SCENARIOS], dict(tally)


def run(root):
    root = location(root)
    hw = hardware(root)
    if hw["available"] < 4096 or hw["free"] < 8192+512 or hw["physical"] < 4:
        raise ValueError("Capacidad insuficiente para la calibración registrada.")
    start, parent = monotonic(), psutil.Process()
    root.mkdir(parents=True, exist_ok=False)
    workers = min(hw["physical"]-1, 4)
    manifest = dict(design=DESIGN, protocol=PROTOCOL, recipe=RECIPE_SHA, started=_utc(), workers=workers,
                    threads=1, versions=initialize(), cpu_limit=CPU, disk_limit=DISK, hardware=hw,
                    script=sha256(Path(__file__).read_bytes()).hexdigest())
    (root/"design.json").write_text(canonical(manifest), encoding="utf8")
    spent, checksums, failures, pending = {}, {}, {}, {}
    started = peak = 0
    used = 2*MIB
    state = "interrumpida"
    try:
        with mp.get_context("spawn").Pool(workers, initializer=initialize, initargs=(1,True)) as pool:
            while len(checksums)+len(failures) < len(DESIGN):
                rss = 0
                for proc in [parent, *parent.children()]:
                    with proc.oneshot():
                        times = proc.cpu_times()
                        rss += proc.memory_info().rss
                        spent[proc.pid] = times.user+times.system
                peak = max(peak,rss)
                if (sum(spent.values()) >= CPU-60 or monotonic()-start > CPU or
                        psutil.virtual_memory().available < MIB*512 or shutil.disk_usage(root).free < 8250*MIB):
                    state = "límite de recursos"
                    break
                while started < len(DESIGN) and len(pending) < workers:
                    if used+(len(pending)+1)*(SLOT+MIB) > DISK:
                        break
                    name, seed = DESIGN[started]
                    key = f"{name}-{seed}"
                    path = root/key
                    path.mkdir()
                    pending[key] = pool.apply_async(_evaluate, (name, seed, path))
                    started += 1
                if not pending:
                    state = "límite de disco"
                    break
                ready = [key for key, result in pending.items() if result.ready()]
                if not ready:
                    next(iter(pending.values())).wait(.25)
                    continue
                for key in ready:
                    sha, failure = pending.pop(key).get()
                    if failure:
                        failures[key] = failure
                    else:
                        checksums[key] = sha
                    used += sum(f.stat().st_size for f in (root/key).iterdir())
                if (len(checksums)+len(failures)) % 8 == 0 or failures:
                    print(f"{len(checksums)} correctas, {len(failures)} fallos, {sum(spent.values()):.2f} s CPU, "
                          f"{used/MIB:.2f} MiB reservados", flush=True)
            else:
                state = "completa" if not failures else "con fallos"
    finally:
        t = parent.cpu_times()
        spent[parent.pid] = t.user+t.system
        receipt = dict(started=started, done=len(checksums), failures=failures, pending=list(pending), state=state,
                       peak=peak, finished=_utc(), cpu=sum(spent.values()), wall=monotonic()-start, sha=checksums)
        (root/"receipt.json").write_text(canonical(receipt), encoding="utf8")
    if state != "completa":
        raise SystemExit("Preservar intentos y revisar el registro. Sin sustituciones.")
    rows, tally = inspect(root, checksums)
    strong = all(r["cash_cuts"] < 3*r["paths"] for r in rows if r["scenario"] in ("positive","negative"))
    t = parent.cpu_times()
    spent[parent.pid] = t.user+t.system
    report = dict(protocol=PROTOCOL, recipe=RECIPE_SHA, design_sha=digest(manifest), started=manifest["started"],
                  finished=_utc(), cpu=sum(spent.values()), wall=monotonic()-start, peak=peak, workers=workers,
                  versions=manifest["versions"], index_sha=digest(checksums), trials=tally, scenarios=rows,
                  paths=len(checksums), failed=len(failures), technical_controls=strong,
                  bytes_before_summary=sum(f.stat().st_size for f in root.rglob("*") if f.is_file()),
                  calibration="inconclusa")
    (root/"summary.json").write_text(json.dumps(report, indent=2,ensure_ascii=False)+"\n", encoding="utf8")
    print(canonical({k:v for k,v in report.items() if k != "scenarios"}))
    if not strong or report["cpu"] > CPU or report["bytes_before_summary"]+MIB > DISK:
        raise SystemExit("No se superaron los controles de calibración.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    run(parser.parse_args().output)
