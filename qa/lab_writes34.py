"""Medición local de transacciones ficticias independientes con sincronización completa."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import psutil

from quant_terminal.discovery.journal import Journal, _open
from quant_terminal.discovery.config import canonical, digest

MODES = ("DELETE","TRUNCATE","PERSIST")


def measure(folder,mode):
    assert mode in MODES
    log = Journal.create(folder,dict(budget={"storage":32},source="synthetic"))
    proc = psutil.Process()
    usage = proc.io_counters()
    with closing(_open(log.path)) as db:
        assert db.execute("PRAGMA journal_mode="+mode).fetchone()[0]==mode.lower()
        assert db.execute("PRAGMA synchronous").fetchone()==(2,)
        start = perf_counter()
        for n in range(75):
            log.append("charge",ordinal=n,size=1,transaction=db)
            log.append("finished",key=f"i{n}",detail={"sha":digest(n),"units":[n]*1024},transaction=db)
        seconds = perf_counter()-start
    used = proc.io_counters()
    checked = Journal.load(folder,log.id,True)
    assert len(checked.events)==151 and checked.head==log.head and log.result_hash==checked.result_hash
    return dict(mode=mode,seconds=seconds,writes=used.write_count-usage.write_count,
                written=used.write_bytes-usage.write_bytes,sha=checked.result_hash)


def main():
    if not __debug__:
        raise ValueError("Las comprobaciones son obligatorias.")
    with TemporaryDirectory(prefix="qt034-write-") as name:
        trials=[measure(Path(name),m) for m in MODES+MODES[::-1]]
        assert len({r["sha"] for r in trials})==1
        print(canonical(trials))


if __name__=="__main__":
    main()
