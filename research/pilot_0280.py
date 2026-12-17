"""Único piloto ASD-02 y réplica. La aplicación solo admite reproducciones de la receta sellada."""
import argparse
from datetime import datetime, UTC
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from time import monotonic, process_time

from quant_terminal.discovery.config import canonical
from quant_terminal.discovery.futures import contract, sources
from quant_terminal.discovery.futures.panel import prepare
from quant_terminal.discovery.journal import Journal, location, valid_id
from quant_terminal.discovery.resources import MIB
from quant_terminal.discovery.runtime import DiscoveryRuntime
from .audit_futures_0280 import audit

ROOT = Path(__file__).resolve().parents[1]
BUDGET = contract.BUDGET


def save(path,data):
    with path.open("x", encoding="utf8") as f:
        f.write(canonical(data)+"\n")


def reserve(root, stage, commit, now):
    if (stage not in ("primary","replica") or not re.fullmatch("[0-9a-f]{40}",commit) or now.tzinfo != UTC
            or (datetime.fromisoformat(BUDGET[stage+"_deadline"])-now).total_seconds() < 3700
            or (root/(stage+".start")).exists()):
        raise ValueError("Intento ya registrado, sin tiempo o sin referencia publicada.")
    parent = None
    if stage == "replica":
        prior = root/"primary.json"
        if not prior.is_file():
            raise ValueError("Falta el control de la primaria.")
        info = json.loads(prior.read_bytes())
        if (info["verified"] is not True or info["preflight"] != commit or not valid_id(info["id"])
                or info["usage"]["cpu"] > BUDGET["per_run_cpu_s"] or info["bytes"] > BUDGET["per_run_mib"]*MIB):
            raise ValueError("Primaria no verificada.")
        parent = info["id"]
    save(root/(stage+".start"),dict(stage=stage,at=now.isoformat(),preflight=commit,parent=parent))
    return parent


def compare(first, second):
    keys = {f"i{i}-{n}" for i in range(3) for n in range(1,17)} | {"e0","e1","e2"}
    return (set(first["trials"]) == keys and all(first[k] == second[k] for k in
            ("result_hash","trials","hashes","clock_sha","versions","signature","manifest")))


def _gate(commit):
    def git(*args):
        return subprocess.check_output(["git",*args],cwd=ROOT,text=True,timeout=40).strip()
    if (not contract.HISTORY or git("rev-parse","HEAD") != commit or git("branch","--show-current") != "main"
            or git("ls-remote","origin","refs/heads/main") != commit+"\trefs/heads/main"
            or git("status","--porcelain","--untracked-files=all")
            or git("log","-1","--pretty=%H","--","results/discovery-0.28.0/preflight.json") != commit):
        raise ValueError("Se exige main limpio y el preflight verificado en GitHub.")
    data = json.loads((ROOT/"results/discovery-0.28.0/preflight.json").read_bytes())
    if data["verdict"] != "apto" or any(data[k] != v for k,v in contract.HISTORY.items()):
        raise ValueError("Falta la publicación previa del manifiesto admisible.")


def _checked(log, stage, commit):
    meter = process_time()

    def checkpoint():
        if process_time()-meter >= 490 or datetime.now(UTC) >= datetime.fromisoformat(BUDGET[stage+"_deadline"]):
            raise ValueError("Sin margen para el siguiente control de conciliación.")

    journal = Journal.load(log.path.parent,log.id,verify=True)
    end = journal.events[-1]
    if end["kind"] != "completed" or journal.meta["pilot"] != stage:
        raise ValueError("Ejecución incompleta. Conservar su diario.")
    print("Comienza la conciliación del diario cerrado.",flush=True)
    panel = prepare(journal.meta["config"],None)
    control = audit(journal,panel,checkpoint)
    checkpoint()
    spent = process_time()-meter
    size = sum(f.stat().st_size for f in journal.path.parent.glob(journal.id+".*"))
    usage = end["usage"]
    if (spent >= 500 or usage["cpu"] > BUDGET["per_run_cpu_s"] or usage["seconds"] > BUDGET["active_s"]
            or size > BUDGET["per_run_mib"]*MIB or journal.result_hash != end["result_hash"]):
        raise ValueError("Exceso de recursos o huellas inconsistentes.")
    panel_info = log.slots["panel"]
    return dict(id=journal.id,stage=stage,preflight=commit,signature=journal.meta["signature"],bytes=size,
                manifest=contract.HISTORY["sha256"],usage=usage,check_cpu=spent,at=datetime.now(UTC).isoformat(),
                **{k:panel_info[k] for k in ("versions","clock_sha","hashes")},**control)


def run(stage, commit, resume=False):
    start = monotonic()
    _gate(commit)
    path = location(Path(os.environ["LOCALAPPDATA"])/"QuantTerminal"/"discovery")
    root = location(sources.data_root().parent/"pilot")
    root.mkdir(exist_ok=True,parents=True)
    if (shutil.disk_usage(root).free < (BUDGET["reserve_mib"]+BUDGET["history_mib"])*MIB
            or (root/(stage+".json")).exists()):
        raise ValueError("Reserva insuficiente o control ya guardado.")
    runtime = DiscoveryRuntime(path)
    try:
        if resume:
            initial = json.loads((root/(stage+".start")).read_bytes())
            ref = json.loads((root/(stage+".journal")).read_bytes())
            if initial["preflight"] != commit or Journal.load(path,ref["id"]).meta["pilot"] != stage:
                raise ValueError("No se reabre un piloto diferente.")
            runtime.request("resume",ref,None)
        else:
            parent = reserve(root,stage,commit,datetime.now(UTC))
            config = {"config":{"source":"asd02"},"budget":{"profile":"balanced"}}
            if parent:
                result = runtime._launch("repeat",{"id":parent},None,pilot=stage)
            else:
                result = runtime._launch("start",config,None,pilot=stage)
            save(root/(stage+".journal"),{"id":result["id"]})
        while runtime.active:
            state = runtime.request("status",{},None)
            print(f'{stage} · {state["done"]}/51 · {state["trained"]} ajustes · '
                  f'{state["usage"]["cpu"]:.1f} s CPU · {state["bytes"]/MIB:.2f} MiB',flush=True)
            runtime.current.thread.join(8)
        final = runtime.request("status",{},None)
        if final["state"] != "completed":
            raise ValueError(f'Estado {final["state"]} · {final["error"]}')
        report = _checked(runtime.current.log,stage,commit)
        verified = True
        if stage == "replica":
            first = json.loads((root/"primary.json").read_bytes())
            verified = final["match"] is True and compare(first,report)
        report.update(verified=verified,wall=monotonic()-start,parent_cpu_including_coordinator=process_time())
        save(root/(stage+".json"),report)
        print(canonical({k:report[k] for k in ("verified","result_hash","usage","bytes","check_cpu","wall",
                                               "fits","scenarios","predictions")}),flush=True)
        if not verified:
            raise ValueError("La réplica discrepa. Se bloquea la interpretación.")
    finally:
        runtime.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage",choices=("primary","replica"))
    parser.add_argument("commit")
    parser.add_argument("--resume",action="store_true")
    args = parser.parse_args()
    run(args.stage,args.commit,args.resume)
