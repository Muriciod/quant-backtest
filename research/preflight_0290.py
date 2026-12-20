"""Un solo inventario reproducible de ASD-03. Sin adquisiciones, etiquetas, señales ni ajustes."""
import csv
from datetime import datetime, UTC
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import shutil
import subprocess
from time import monotonic, process_time

import psutil

from quant_terminal.discovery.adaptive import inputs
from quant_terminal.discovery.adaptive.contract import ASSETS, BUDGET, PROTOCOL, RECIPE, RECIPE_SHA, read_recipe
from quant_terminal.discovery.config import digest
from quant_terminal.discovery.futures import sources
from quant_terminal.discovery.futures.contract import HISTORY
from quant_terminal.discovery.resources import MIB

ROOT = Path(__file__).resolve().parents[1]
DEST = inputs.ELIGIBILITY.parent
PARENT = "results/discovery-0.28.0/manifest.json"
OUTPUTS = ["coverage.csv","manifest.json","preflight.json","eligibility.json"]


def _gate():
    def git(*args):
        return subprocess.check_output(["git",*args],cwd=ROOT,text=True).strip()
    branch = git("symbolic-ref","HEAD")
    if (git("rev-parse","HEAD")!=inputs.SYNTHETIC or
            git("ls-remote","origin",branch)!=inputs.SYNTHETIC+"\t"+branch or
            git("diff","HEAD","--name-only","--","quant_terminal/discovery","docs/validacion-asd-03.md",
                "docs/protocolo-asd-03.md","results/discovery-0.29.0") or
            sha256((DEST/"calibration.json").read_bytes()).hexdigest()!=inputs.CALIBRATION_SHA or
            sha256((ROOT/PARENT).read_bytes()).hexdigest()!=HISTORY["sha256"]):
        raise ValueError("Falta comprobar el registro, el dictamen sintético o sus huellas en Git.")
    read_recipe()
    if any((DEST/name).exists() for name in OUTPUTS):
        raise ValueError("Ya se registró el inventario. No se reemplaza.")
    if shutil.disk_usage(DEST).free<(BUDGET["reserve_mib"]+BUDGET["preflight_mib"])*MIB:
        raise ValueError("No hay espacio para el inventario con su reserva.")


def _raw(value):
    return (json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode()


def _matrix(rows):
    buf = StringIO()
    writer = csv.DictWriter(buf,fieldnames=[*rows[0],"utc_start","utc_end_exclusive","1h","4h","15m","5m","1m"])
    writer.writeheader()
    for row in rows:
        writer.writerow(row|dict(utc_start="2021-01-01T00:00:00Z",utc_end_exclusive="2023-01-01T00:00:00Z")|
                        {"1h":"original","4h":"derivada","15m":"solo_factibilidad",
                         "5m":"solo_factibilidad","1m":"excluida"})
    return buf.getvalue().encode()


def inventory(entries,rows):
    if list(entries)!=list(sources.catalog()) or len(entries)!=360:
        raise ValueError("Se exigen los 360 registros mensuales.")
    for asset,r in zip(ASSETS,rows,strict=True):
        if r["symbol"]!=asset+"USDT" or r["sha256"]!=digest([e for m,e in entries.items() if m.asset==asset]):
            raise ValueError("Las huellas por símbolo no concuerdan con el manifiesto original.")
    return dict(source_manifest=PARENT,source_sha256=HISTORY["sha256"],provider=RECIPE["provider"],
                months=len(entries),archives=sum("archive" in e for e in entries.values()),
                checksums=sum("archive" in e for e in entries.values()),rest=sum("rest" in e for e in entries.values()),
                bytes_without_checksums=sum(e.get(k,{}).get("bytes",0) for e in entries.values() for k in ("archive","rest")),
                columns=["symbol","kind","period","sha256_canonical_parent_record"],
                records=[[m.symbol,m.kind,m.period,digest(e)] for m,e in entries.items()])


def run():
    _gate()
    start,clock = monotonic(),process_time()
    utc = datetime.now(UTC).isoformat()
    entries = sources.manifest(sources.data_root(),HISTORY)
    series = inputs.read_originals()
    parsed = monotonic()
    rows = inputs.coverage(series)
    manifest = inventory(entries,rows)
    files = {"coverage.csv":_matrix(rows),"manifest.json":_raw(manifest)}
    proof = dict(verdict="apto",design="history",phase="A/B",version=RECIPE["version"],protocol=PROTOCOL,
                 recipe=RECIPE_SHA,synthetic=inputs.SYNTHETIC,calibration=inputs.CALIBRATION_SHA,
                 calendar=RECIPE["designs"]["history"],enabled=["1h","4h"],
                 feasibility_only=RECIPE["input"]["feasibility_only"],coverage=rows,
                 **{k:v for k,v in manifest.items() if k not in ("columns","records")},
                 manifest_sha256=sha256(files["manifest.json"]).hexdigest(),
                 coverage_sha256=sha256(files["coverage.csv"]).hexdigest())
    memory = psutil.Process().memory_info()
    result = dict(started=utc,completed=datetime.now(UTC).isoformat(),cpu_s=process_time()-clock,
                  wall_s=monotonic()-start,parse_s=parsed-start,peak_rss_bytes=getattr(memory,"peak_wset",memory.rss),
                  network_market_bytes=0,new_cache_bytes=0,spend=0,missing=0,labels=0,returns=0,fits=0,
                  primary="pendiente del titular",replica="pendiente",confirmed=False,**proof)
    files["preflight.json"] = _raw(result)
    files["eligibility.json"] = _raw(proof|dict(preflight_sha256=sha256(files["preflight.json"]).hexdigest()))
    size = sum(map(len,files.values()))
    if (result["cpu_s"]>=BUDGET["preflight_cpu_s"] or result["wall_s"]>=3600*BUDGET["human_hours"]
            or size>BUDGET["preflight_mib"]*MIB):
        raise ValueError("Se alcanzó el presupuesto de inventario.")
    for name in OUTPUTS:
        with (DEST/name).open("xb") as f:
            f.write(files[name])
        print(name,len(files[name]),sha256(files[name]).hexdigest())
    print(result["verdict"],result["wall_s"],result["cpu_s"],result["peak_rss_bytes"],size)


if __name__=="__main__":
    run()
