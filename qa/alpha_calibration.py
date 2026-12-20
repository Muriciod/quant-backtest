"""Diagnóstico reducido de publicación. Ejecutar con python -m qa.alpha_calibration ARCHIVO_NUEVO."""
from pathlib import Path
from time import monotonic, process_time
import json
import sys

import psutil

from quant_terminal.discovery.workers import initialize
from quant_terminal.discovery.alpha.diagnostic import run, MODES, SIZES, lab, search


def main(path):
    started = monotonic()
    limits = lab.RECIPE["diagnostic_limits"]
    versions = initialize(limits["threads"])
    attempts = []
    output = dict(versions=versions, calibration=lab.RECIPE_SHA, methods=search.METHODS_SHA, runs=attempts,
                  status="incomplete", trials_per_fold=sum(SIZES), workers=1, verdict="reduced")
    process = psutil.Process()
    with path.open("x", encoding="utf8", newline="\n") as f:
        try:
            for seed in lab.RECIPE["diagnostic_seeds"]:
                for scenario in lab.SCENARIOS:
                    if (monotonic()-started>limits["active_s"]-120 or process_time()>limits["cpu_s"]-120
                            or psutil.virtual_memory().available < 2*1024**3):
                        raise RuntimeError("Reserva del diagnóstico alcanzada.")
                    output["pending"] = [seed,scenario]
                    attempts.append(run(seed,scenario))
                    del output["pending"]
                    print(seed, scenario, len(attempts), flush=True)
            output["aggregate"] = {mode: lab.aggregate([r["modes"][mode] for r in attempts]) for mode in MODES}
            output["status"] = "completed"
        finally:
            info = process.memory_info()
            output.update(cpu_s=process_time(), active_s=monotonic()-started,
                          peak_bytes=getattr(info,"peak_wset",info.rss))
            json.dump(output, f, ensure_ascii=False, allow_nan=False, indent=2)
            f.write("\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
