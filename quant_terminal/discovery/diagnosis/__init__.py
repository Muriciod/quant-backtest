"""CAL-032. La versión ejecutable original permanece en discovery.multi."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REFERENCE_SHA = "b40e6566aec2bf732552139ef329f2cedc24f36521b99d497cf5605056ef64db"


def verify_reference(root=HERE.parents[2]):
    raw = (HERE / "reference.json").read_bytes()
    if sha256(raw).hexdigest() != REFERENCE_SHA:
        raise ValueError("Manifiesto del comparador modificado.")
    reference = json.loads(raw)
    # PyInstaller verifica los fuentes antes de empaquetarlos en el ejecutable.
    if not getattr(sys, "frozen", False):
        for name, expected in reference["files"].items():
            if sha256((root / name).read_bytes()).hexdigest() != expected:
                raise ValueError("Cambió el comparador 0.31.0 en " + name)
    from ..multi.contract import read_recipe
    read_recipe()
    return reference
