"""Informe agregado transportable. Su consulta no abre los mercados ni crea una campaña."""
from hashlib import sha256
import json
from pathlib import Path

from .contract import HISTORY, RECIPE_SHA

FILE = Path(__file__).resolve().parents[3]/"results"/"discovery-0.28.0"/"summary.json"
SHA = "9d2fa1d07c236489336ae4492bd9fab949c1ccd0a0503fb915c3e6c3696a3e71"


def load():
    try:
        with FILE.open("rb") as f:
            raw = f.read(1024**2)
        if sha256(raw).hexdigest() != SHA:
            raise ValueError("Cambió el informe publicado de ASD-02.")
        data = json.loads(raw)
        if data["recipe"] != RECIPE_SHA or data["manifest"] != HISTORY["sha256"]:
            raise ValueError("La receta y el informe no coinciden.")
        return data
    except OSError as exc:
        raise ValueError("Falta el resumen ASD-02 en la distribución. Extraé la carpeta completa.") from exc


def _samples(data):
    # El informe completo clasifica por desenlace. El selector solo conoce el instante.
    rows = sorted(data["examples"].values(), key=lambda x: (x["key"], x["period"], x["index"]))
    return {f"{x['key']}-{x['period']}-{x['index']}": x for x in rows}


def overview():
    data = load()
    data["examples"] = {k:{f:x[f] for f in ("asset","key","period","index","signal")}
                        for k,x in _samples(data).items()}
    return data


def example(name, reveal=False):
    samples = _samples(load())
    if type(name) is not str or name not in samples or type(reveal) is not bool:
        raise ValueError("Ejemplo de ASD-02 no disponible.")
    entry = samples[name]
    if not reveal:
        entry.pop("outcome")
        entry.pop("trade")
        entry["chart"] = entry["chart"][:24]
        if entry["veto"] in ("riesgo", "ocupada", "capacidad"):
            entry["veto"] = None
    return entry
