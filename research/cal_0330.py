"""Única ronda de evaluación de CAL-033 con diario local y resultados públicos agregados."""
from contextlib import closing
from pathlib import Path
import shutil
from time import monotonic, process_time

from quant_terminal.discovery.config import canonical, digest
from quant_terminal.discovery.journal import Journal, acquire, ids
from quant_terminal.discovery.lab import calibration as cal
from quant_terminal.discovery.resources import MIB

ROOT = Path.home()/"QuantBacktest"/"ASD-06"/"CAL-033"
PUBLIC = Path("results/discovery-0.33.0/calibration.json")


def main():
    with closing(acquire(ROOT)):
        if ids(ROOT) or PUBLIC.exists():
            raise ValueError("La evaluación tiene registro previo.")
        log = Journal.create(ROOT, dict(study="CAL-033", protocol="eedd650", budget=dict(storage=1024)))
        start, cpu = monotonic(), process_time()
        for i, case in enumerate(cal.CASES):
            if (monotonic()-start > 3480 or process_time()-cpu > 7080 or
                    shutil.disk_usage(ROOT).free < 10272*MIB or (i+1)*135 > 5000):
                log.append("limited")
                raise ValueError("Parada por presupuesto de evaluación.")
            log.append("charge", key=f"c{i}", trials=135, case=case, market=3309000+i, search=13309000+i)
            summary, evidence = cal.run(i, True, lambda seal: log.append("frozen", key=f"f{i}", seal=seal))
            log.append("finished", key=f"r{i}", detail=evidence, summary=summary)
            print(i+1, case, round(monotonic()-start, 2), flush=True)
        log.append("completed", seconds=monotonic()-start, cpu=process_time()-cpu, fingerprint=log.result_hash)
        log = Journal.load(ROOT, log.id, verify=True)
        rows = []
        for i, case in enumerate(cal.CASES):
            row = log.slots[f"r{i}"]["summary"]
            detail = log.detail(f"r{i}")
            if (row["case"] != case or row["seal"] != log.slots[f"f{i}"]["seal"] or
                    row["seal"] != detail["frozen"] or row["seal"] != digest({
                        a: [f["choice"] for f in arm["folds"]] for a, arm in detail["engines"].items()})
                    or sum(a["trials"] for a in row["arms"].values()) != 135):
                raise ValueError("Sello, orden o presupuesto incongruente.")
            rows.append(row)
        PUBLIC.parent.mkdir(exist_ok=True, parents=True)
        with PUBLIC.open("x", encoding="utf8", newline="\n") as out:
            out.write(canonical(dict(study="CAL-033", rows=rows, fingerprint=log.result_hash,
                        cpu=log.events[-1]["cpu"], seconds=log.events[-1]["seconds"]))+"\n")


if __name__ == "__main__":
    main()
