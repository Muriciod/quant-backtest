"""Comprueba la búsqueda autónoma con mercado ficticio, sin originales ni proveedores."""
from argparse import ArgumentParser
from time import monotonic
from uuid import uuid4

from quant_terminal.discovery.config import digest
from quant_terminal.discovery.journal import location
from quant_terminal.discovery.lab import report, runtime, study
from .window import LOCAL


def check(workers, adaptive=False):
    folder = location(LOCAL/"qa-034"/("agenda-"+uuid4().hex[:10]))
    lab = runtime.Lab(folder)
    print(folder, flush=True)
    c = dict(source="synthetic", mode="local", steps=[60], styles=["day"], assets=["BTC","ETH"],
             trials=145, seconds=1200, ram=2048, storage=128, workers=workers)
    if adaptive:
        c = dict(source="synthetic",mode="local",trials=1803,seconds=3000,ram=1536+1024*workers,
                 storage=1024,workers=workers)
    before = monotonic()
    state = lab.request("start", dict(config=c))
    lab.thread.join(c["seconds"]+120)
    assert not lab.active
    end = lab.request("status", {})
    assert state["id"] == end["id"] and end["state"] == "completed", end
    log = study.load(lab.root, state["id"], True)
    assert not end["calls"] and log.meta["config"]["source"] == "synthetic"
    assert end["batches"] and "selection" in log.slots
    seal = log.slots["selection"]
    assert not any(e["kind"] == "proposed" for e in log.events[seal["seq"]:])
    assert not any(e.get("stage") == "outer" for e in log.events[:seal["seq"]])
    assert end["trials"] == end["done"] == c["trials"]-3+len(seal["selected"])
    compact = lab.root/end["package"]
    private = lab.root/lab.request("export", dict(id=log.id, full=True))
    for item in (compact, private):
        assert report.verify(item)["hash"] == log.result_hash
    sizes = [p.stat().st_size for p in (log.path, compact, private)]
    assert sum(sizes) < log.quota
    economics = {}
    for key, e in log.slots.items():
        if e["kind"] == "finished":
            value = log.detail(key)
            value.pop("seconds")
            economics[key] = digest(value)
    totals = report.totals(log)
    assert totals["economic_sha"] == digest(economics)
    if adaptive:
        assert end["batches"]>5 and end["fits_ok"] and end["fits_failed"]
        assert end["specialists"] and end["asset_specialists"] and totals["adaptive"] and not end["calls"]
        assert set(totals["families"])=={"recovery","persistence","residual"}
        assert len(totals["activity"])==2
        print("Lotes", end["batches"], "modelos",end["fits_ok"],end["fits_failed"],
              "adaptadas",totals["adaptive"],"especialistas",end["specialists"],"principales",totals["tested"],
              "duplicados",end["duplicates"],"selección",seal["selected"],flush=True)
    print("Procesos", workers, "tiempo", round(monotonic()-before, 2),
          "cargos", end["trials"], "controles", end["controls"], "propuestas", end["proposed"],
          "tiempos", end["usage"], "bytes", sizes, "huella económica", digest(economics), flush=True)
    return digest(economics)


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--workers", type=int, choices=(1, 2, 4), default=1)
    parser.add_argument("--adaptive",action="store_true")
    parser.add_argument("--compare")
    args = parser.parse_args()
    actual = check(args.workers,args.adaptive)
    if args.compare:
        assert actual == args.compare
