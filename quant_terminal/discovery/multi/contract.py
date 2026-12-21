"""Receta registrada y plan fijado antes de abrir históricos."""
from hashlib import sha256
import json
from pathlib import Path

from ..alpha import contract as parent
from ..alpha.contract import ASSETS, guard, remaining, windows
from ..resources import capacity

PROTOCOL = "0b71c46b6a7f11c64d1f0c93e6e8c8c0445808f1"
RECIPE_SHA = "d168d1f0de5eb4185725a437dfe19f172d8ec499d5b6282032e686d7aa07cb15"
HASHES = {"recipe": RECIPE_SHA,
          "grammar": "90ff2f1eee0c19a3389c153fdcd58dc8286bb861042872412fe05534eb46a3d5",
          "margin": "46b0dfb1e6c51fd939a54edce25c4d5c2e294bce66e48f8ea6d89cfc661a3d38"}
RESULTS = Path(__file__).resolve().parents[3]/"results"/"discovery-0.31.0"
PUBLICATION = "23fd2303bb6f55d932e85fcc448564f976b82955"
EVIDENCE = {
    "benchmark": "4939704ca194feaa878369fe1a6035d990ef1560f19a0ed15190671ae04073b1",
    "calibration": "90019b95d4d1271539edff1b70f41ae707178c6fa94ae5e7048948a2567b2bda",
    "eligibility": "e48ccfc43c81f335370924af289737e853197ff4d735b30662422a0c7e6212f4",
    "plan": "14743517882bc8b1b4da97314db1f53c7507858c20c8bf0e7e1b3c173f2fd8fd",
}


def verified(path, expected):
    raw = path.read_bytes()
    if sha256(raw).hexdigest()!=expected:
        raise ValueError("No coincide la evidencia registrada de ASD-05.")
    return json.loads(raw)


def read_recipe():
    parent.read_recipe()
    parts = {k:verified(Path(__file__).with_name(k+".json"),v) for k,v in HASHES.items()}
    if parts["recipe"]["parent"]!=parent.RECIPE_SHA:
        raise ValueError("Cambió la receta heredada.")
    return parts.pop("recipe") | parts


RECIPE = read_recipe()
PROFILES = RECIPE["profiles"]
PLAN = RECIPE["planning"]
CAL = RECIPE["calibration"]
SCENARIOS = CAL["scenarios"]


def evidence():
    return {k:verified(RESULTS/(k+".json"),v) for k,v in EVIDENCE.items()}


def preflight():
    if not PUBLICATION:
        raise ValueError("Faltan el dictamen técnico y la habilitación publicados.")
    from . import data
    proof = evidence()
    info = data.preflight()
    if (info["minutes"]!=proof["plan"]["minutes"] or proof["plan"]["recipe"]!=RECIPE_SHA
            or proof["calibration"]["status"]!="completed" or len(proof["calibration"]["runs"])!=34
            or proof["benchmark"]["stats"]["done"]!=180 or info["manifest"]!=EVIDENCE["eligibility"]):
        raise ValueError("El manifiesto cambió tras el registro.")
    return info | dict(publication=PUBLICATION)


def experiment(values,preset):
    if type(values) is not dict or type(preset) is not str or preset not in PROFILES:
        raise ValueError("Elegí un perfil registrado.")
    source = values.get("source")
    if source=="asd05" and preset in ("night","intensive"):
        design,scenario = "history","historical"
    elif source=="synthetic":
        design,scenario = "demo" if preset=="test" else "mirror","positive"
    elif source=="calibration":
        design,scenario = "demo","all"
    else:
        raise ValueError("Modalidad o duración no habilitada.")
    spec = dict(source=source,preset=preset,design=design,scenario=scenario,seed=RECIPE["seed"],quota=4)
    allowed = {"quota"} | ({"seed","scenario"} if source=="synthetic" else set())
    if any(k not in spec or type(v) is not type(spec[k]) or k not in allowed and v!=spec[k]
           for k,v in values.items()):
        raise ValueError("Parámetros fuera del contrato ASD-05.")
    spec.update(values)
    if (not 0<=spec["seed"]<2**31 or not 4<=spec["quota"]<=64 or
            source=="synthetic" and spec["scenario"] not in SCENARIOS):
        raise ValueError("Semilla, cuota o escenario inválido.")
    return spec


def batches(spec,scale=1):
    if spec["design"]=="demo":
        return PLAN["demo"]
    if spec.get("benchmark"):
        return PLAN["benchmark"]
    plan = verified(RESULTS/"plan.json",EVIDENCE["plan"])
    n = plan["batches"][spec["preset"]]
    n = min(395,n*scale//plan["workers"])
    if n<1:
        raise ValueError("Capacidad insuficiente para un lote.")
    return [100*min(4,n)] + [100]*max(0,n-4)


def limits(hw,spec,spent=0,scale=None):
    output = spec["quota"]*1024
    if hw["free"]+spent<output+8192:
        raise ValueError("Espacio insuficiente para la cuota y la reserva de 8 GiB.")
    ram = min(hw["ram"]//2,hw["available"]*7//10,hw["available"]-1024)
    demo = spec["design"]=="demo"
    workers = min(capacity(hw),1 if spec["source"]=="calibration" else 2,
                  (ram-(512 if demo else 1536))//(512 if demo else 2048))
    if workers<1:
        raise ValueError("RAM insuficiente para el panel. Cerrá otras aplicaciones.")
    if scale is None:
        scale = workers
    if type(scale) is not int or not 1<=scale<=2:
        raise ValueError("Capacidad no registrada.")
    n = 3*sum(batches(spec,scale))
    return dict(**PROFILES[spec["preset"]],preset=spec["preset"],workers=workers,threads=1,ram=ram,
                scale=scale,reserve=8192,storage=output*2//5,output=output,
                trials=0 if spec["source"]=="calibration" else n)


def projection(b):
    return b["trials"]


def rounds(spec):
    if spec["source"]=="calibration":
        return dict(test=1,balanced=2,night=200,intensive=200)[spec["preset"]]
    return 200 if spec["preset"] in ("night","intensive") else 0
