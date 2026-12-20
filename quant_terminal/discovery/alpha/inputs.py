"""Solo evidencia publicada y cobertura del inventario mensual verificado."""
from pathlib import Path

from ..adaptive import inputs as previous
from . import contract as c

RESULTS = Path(__file__).resolve().parents[3]/"results"/"discovery-0.30.0"
CALIBRATION_SHA = "b0d0a232231bb9e6aadd159fb4377ee89454120767cf5664e8a38cc7a8ecb50c"
ELIGIBILITY_SHA = "642b6bb2f499062d713b40927bdaeaf869231b78f987d3888e85ed3e8c1c7603"
PUBLICATION = "96199963d0a096624936ff8529fb3e41447588dc"


def evidence():
    proof = c.verified(RESULTS/"calibration.json",CALIBRATION_SHA)
    if (proof["methods"]!=c.RECIPE["methods_sha256"] or proof["calibration"]!=c.RECIPE["calibration_sha256"]
            or proof["status"]!="completed" or len(proof["runs"])!=18):
        raise ValueError("Calibración ausente o incompatible.")
    return proof


def approved():
    c.read_recipe()
    evidence()
    if not PUBLICATION:
        raise ValueError("Falta el registro técnico publicado de ASD-04.")
    proof = c.verified(RESULTS/"eligibility.json",ELIGIBILITY_SHA)
    if (proof["protocol"]!=c.PROTOCOL or proof["recipe"]!=c.RECIPE_SHA or proof["status"]!="apto"
            or proof["source_sha256"]!=c.RECIPE["manifest_sha256"] or proof["months"]!=360
            or proof["enabled"]!=["1h","4h"] or proof["labels"] or proof["returns"]
            or proof["calibration"]!=CALIBRATION_SHA or proof["coverage"]!=previous.approved()["coverage"]):
        raise ValueError("No coincide el preflight publicado.")
    return proof


def verified_series():
    approved()
    return previous.verified_series()


def preflight():
    approved()
    try:
        return previous.preflight()|dict(eligibility=ELIGIBILITY_SHA,preflight=PUBLICATION)
    except ValueError as exc:
        if not isinstance(exc.__cause__,FileNotFoundError):
            raise
        from ..futures import sources
        root = sources.data_root()
        try:
            entries = sources.manifest(root,previous.HISTORY)
        except FileNotFoundError:
            raise ValueError("Falta manifest.json de la caché ASD-02.") from exc
        missing = []
        for month,entry in entries.items():
            parts = ["zip","check"] if "archive" in entry else []
            if "rest" in entry:
                parts.append("rest")
            for part in parts:
                path = sources.cache_file(root,month,part)
                if not path.is_file():
                    missing.append(path.name)
        if missing:
            raise ValueError("Faltan originales de ASD-02. "+", ".join(missing)) from exc
        raise
