"""Calibración congelada. No requiere datos de mercado."""

import argparse
from pathlib import Path
import pandas as pd

from quant_backtest.calibration import calibrate

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output
    output.mkdir(parents=True, exist_ok=False)
    for name, rows in zip(("coverage", "family"), calibrate()):
        pd.DataFrame(rows).to_csv(output / f"{name}.csv", index=False, lineterminator="\n")
