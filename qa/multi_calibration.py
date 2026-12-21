"""Evaluación registrada de ASD-05. python -m qa.multi_calibration ARCHIVO_NUEVO."""
import json
from pathlib import Path
import sys
from time import monotonic, process_time

import psutil

from quant_terminal.discovery.workers import initialize
from quant_terminal.discovery.multi.contract import CAL, HASHES, PLAN, PROTOCOL, SCENARIOS


def main(path):
    start = monotonic()
    versions = initialize()
    from quant_terminal.discovery.multi.calibration import aggregate, run

    rows = []
    result = dict(protocol=PROTOCOL, hashes=HASHES, versions=versions, workers=1, threads=1,
                  trials_per_fold=sum(PLAN["demo"]), runs=rows, status="incomplete", verdict="reduced")
    process = psutil.Process()
    with path.open("x",encoding="utf8",newline="\n") as stream:
        try:
            for seed in CAL["evaluation"]:
                for scenario in SCENARIOS:
                    result["pending"] = [seed, scenario]
                    if (monotonic()-start > 780 or process_time() > 2580
                            or psutil.virtual_memory().available < 2*1024**3
                            or psutil.disk_usage(str(path.resolve().parent)).free < 9*1024**3):
                        raise RuntimeError("Se alcanzó la reserva del diagnóstico.")
                    rows.append(run(seed, scenario))
                    del result["pending"]
                    print(len(rows),seed,scenario,flush=True)
            result.update(status="completed",aggregate=aggregate(rows))
        finally:
            usage = process.memory_info()
            result.update(active_s=monotonic()-start,cpu_s=process_time(),
                          peak_bytes=getattr(usage,"peak_wset",usage.rss))
            json.dump(result,stream,allow_nan=False,ensure_ascii=False,indent=2)
            stream.write("\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
