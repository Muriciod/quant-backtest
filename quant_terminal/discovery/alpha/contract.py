"""Presupuesto fijo por perfil. La ventana nunca envía un universo ni una estrategia."""
from hashlib import sha256
import json
from pathlib import Path

from ..adaptive.contract import ASSETS, RECIPE as PARENT, read_recipe as previous, windows
from ..journal import Limit
from ..resources import capacity

METHODS = "6dc8a7d58e06f225af950ac23f30e7c5e9c1a0b6"
PROTOCOL = "91408057d6ca290b07afb0dd715df80da8f9b965"
RECIPE_SHA = "2d4abc4ea3892b87ab1a61f4e1a0fefb448ea332bac95dfb7db28d2ccd200125"
CALIBRATION = "Reducida e inconclusa para Deep Research. Confirmación bloqueada."


def verified(path, expected):
    raw = path.read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise ValueError(f"Cambió el contrato ASD-04 en {path.name}. Verificá la distribución.")
    return json.loads(raw)


def read_recipe():
    previous()
    path = Path(__file__)
    r = verified(path.with_name("recipe.json"), RECIPE_SHA)
    for k in ("methods","calibration"):
        r[k] = verified(path.with_name(k+".json"),r[k+"_sha256"])
    if (r["id"]!="ASD-04" or r["manifest_sha256"]!=PARENT["input"]["manifest_sha256"]
            or set(r["profiles"])!={"test","balanced","night","intensive"}):
        raise ValueError("Diseño desconocido.")
    for k,p in r["profiles"].items():
        if (p.keys()!={"seconds","cpu","output","close","first","batch","extra"}
                or any(type(v) is not int or v<=0 for v in p.values())
                or p["seconds"]!={"test":900,"balanced":7200,"night":28800,"intensive":86400}[k]
                or p["cpu"]>3*p["seconds"] or p["output"]>65536 or p["close"]>=p["seconds"]
                or p["first"]+p["batch"]*p["extra"]>min(40000,r["methods"]["grid"]["size"])):
            raise ValueError("Perfil ASD-04 inválido.")
    return r


RECIPE = read_recipe()
BUDGET = RECIPE["budget"]
PROFILES = RECIPE["profiles"]


def experiment(values,preset):
    if type(values) is not dict or type(preset) is not str or preset not in PROFILES:
        raise ValueError("Elegí un perfil registrado.")
    source = values.get("source")
    if source=="asd04" and preset in ("night","intensive"):
        design,scenario = "history","historical"
    elif source=="calibration" and preset!="intensive":
        design,scenario = "demo","all"
    elif source=="synthetic":
        design,scenario = ("demo" if preset=="test" else "mirror"),"positive"
    else:
        raise ValueError("Perfil no autorizado para esta investigación.")
    spec = dict(source=source,design=design,scenario=scenario,seed=RECIPE["seed"],preset=preset)
    for k,v in values.items():
        if k not in spec or type(v) is not type(spec[k]) or (
                v!=spec[k] and not (source=="synthetic" and k in ("scenario","seed"))):
            raise ValueError("Parámetros fuera del contrato ASD-04.")
    spec.update(values)
    if (not 0<=spec["seed"]<2**31 or
            source=="synthetic" and spec["scenario"] not in RECIPE["calibration"]["scenarios"]):
        raise ValueError("Semilla o escenario inválido.")
    return spec


def batches(spec,scale=4):
    if spec["design"]=="demo":
        return RECIPE["calibration"]["batches"]
    if spec.get("benchmark") and spec["source"]=="synthetic":
        return RECIPE["planning"]["benchmark_batches"]
    p = PROFILES[spec["preset"]]
    return [n*scale//4 for n in [p["first"]]+[p["batch"]]*p["extra"]]


def repetitions(spec):
    return (9 if spec["preset"]=="test" else 18) if spec["source"]=="calibration" else 1


def limits(hw,spec,spent=0,scale=None):
    p = PROFILES[spec["preset"]]
    if hw["free"]+spent<p["output"]+BUDGET["reserve_mib"]:
        raise ValueError("Espacio insuficiente para la cuota privada y 8 GiB de reserva.")
    ram = min(hw["ram"]//2,hw["available"]*7//10,hw["available"]-1024)
    workers = min(4,capacity(hw),(ram-BUDGET["coordinator_mib"])//BUDGET["worker_mib"])
    if workers<1:
        raise ValueError("RAM disponible insuficiente. Cerrá otras aplicaciones.")
    if scale is None:
        scale = workers
    if type(scale) is not int or not 1<=scale<=4:
        raise ValueError("Escala de campaña inválida.")
    return dict(**p,preset=spec["preset"],workers=workers,threads=1,ram=ram,scale=scale,
                reserve=BUDGET["reserve_mib"],storage=p["output"]*2//5,
                trials=sum(batches(spec,scale))*3*repetitions(spec))


def projection(b):
    plan = RECIPE["planning"]
    by_time = (b["seconds"]-b["close"])*b["workers"]/4/plan["wall_s_per_trial"]
    by_cpu = (b["cpu"]-b["close"])/plan["cpu_s_per_trial"]
    return min(b["trials"],int(min(by_time,by_cpu)/plan["conservative_factor"]))


def remaining(b,phase):
    if phase=="prepare":
        return b["seconds"]-15
    if phase in ("external","supplement"):
        return b["seconds"]-b["close"]//2
    return b["seconds"]-(15 if phase=="report" else b["close"])


def guard(u,b,phase):
    if u["seconds"]>=remaining(b,phase):
        raise Limit("Se agotó el tiempo activo disponible para la etapa. Se conserva el margen de cierre.")
    if u["cpu"]>=b["cpu"]-max(60,b["seconds"]-remaining(b,phase)):
        raise Limit("Límite acumulado de CPU.")
    if u["ram"]>b["ram"] or u["available"]<1024:
        raise Limit("Presión de memoria. Se reserva 1 GiB para el sistema.")
    if u["free"]<b["reserve"]+64:
        raise Limit("Se alcanzó el margen de disco.")
    if u["age"]>BUDGET["timeout_s"]:
        raise Limit("Tiempo de operación agotado.")
