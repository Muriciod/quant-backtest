"""Piloto único CAL-034. python -m qa.lab_calibration34 DIRECTORIO_PRIVADO_NUEVO."""
from hashlib import sha256
from pathlib import Path
import sys
from time import monotonic, process_time

from quant_terminal.discovery.config import canonical
from quant_terminal.discovery.journal import Journal, location
from quant_terminal.discovery.resources import hardware, MIB
from quant_terminal.discovery.workers import initialize


def create_log(root, versions):
    from quant_terminal.discovery.lab import calibration34 as cal

    location(root).mkdir(parents=True)
    return Journal.create(root, dict(stage="verification", versions=versions, workers=1, threads=1,
        protocol=cal.PROTOCOL, search=sha256(Path(cal.__file__).read_bytes()).hexdigest(),
        launcher=sha256(Path(__file__).read_bytes()).hexdigest(), budget=dict(storage=500)))


def main(root):
    start, cpu = monotonic(), process_time()
    versions = initialize(1)
    from quant_terminal.discovery.lab import calibration34 as cal

    cal.verify()
    log = create_log(root, versions)
    try:
        for i in range(cal.STAGES["verification"]):
            hw = hardware(root)
            if (monotonic()-start >= 3480 or process_time()-cpu >= 3480
                    or hw["available"] < 2048 or hw["free"] < 8704):
                raise RuntimeError("Se alcanzó la reserva técnica de verificación.")
            log.append("charge", ordinal=i, size=cal.COST)
            summary, detail = cal.run(i, "verification", lambda seal: log.append("freezing", seal=seal))
            saved = log.append("finished", key=f"r{i}", summary=summary, detail=detail)
            if saved["sha"] != summary["sha"] or monotonic()-start > 3600 or process_time()-cpu > 3600:
                raise RuntimeError("Falló la integridad o el presupuesto de verificación.")
            print(i+1, summary["case"], round(monotonic()-start, 2), flush=True)
        log.append("completed", fingerprint=log.result_hash)
    except (Exception, KeyboardInterrupt) as exc:
        log.append("failed", reason=type(exc).__name__)
        raise
    finally:
        log = Journal.load(root, log.id, verify=True)
        rows = [e["summary"] for e in log.events if e["kind"] == "finished"]
        output = log.meta | dict(status=log.events[-1]["kind"], fingerprint=log.result_hash,
            active_s=monotonic()-start, cpu_s=process_time()-cpu, runs=rows,
            charged=sum(e["size"] for e in log.events if e["kind"] == "charge"),
            aggregate=cal.assess(rows, "verification"))
        raw = (canonical(output)+"\n").encode()
        if log.path.stat().st_size+len(raw) > 512*MIB:
            raise RuntimeError("La salida supera el límite del piloto.")
        with (root/"calibration.json").open("xb") as stream:
            stream.write(raw)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
