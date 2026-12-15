"""Primera fase del estudio. Solo usa datos sintéticos."""

import argparse
from hashlib import sha256
from pathlib import Path

from quant_backtest.flow_inference import calibrate
from quant_backtest.reporting import _write_json


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output
    output.mkdir(parents=True, exist_ok=False)
    protocol = sha256(Path("docs/protocolo-0.5.0.md").read_bytes()).hexdigest()
    rows = calibrate()
    passed = all(r["passed"] for r in rows)
    _write_json(output/"calibration.json", dict(protocol=protocol, scenarios=rows, passed=passed))
    for row in rows:
        print(row)
    print("Calibración suficiente" if passed else "Potencia o cobertura insuficiente. Estudio exploratorio.")
