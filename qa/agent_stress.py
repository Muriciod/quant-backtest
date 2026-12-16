"""Ensayo técnico sin esperas, mercados externos, búsquedas de parámetros ni datos del usuario."""
import argparse
from collections import Counter
from contextlib import closing
from decimal import Decimal as D, localcontext
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter, process_time

import psutil

from quant_backtest.execution import ACCOUNTING_CONTEXT
from quant_terminal.agent.execution import Settings
from quant_terminal.agent.journal import TradeJournal
from quant_terminal.agent.session import Session

# Fijados de antemano para cubrir memoria, relojes, pérdidas, inactividad y rechazos.
CASES = [
    ("semana", 10080, dict(size=.5)),
    ("estadistico", 1440, dict(size=1, model="logistic", scenario="volatile", latency=2)),
    ("sin-entradas", 720, dict(scenario="quiet")),
    ("rechazos", 720, dict(scenario="mixed", fee=100)),
    ("cierre-con-perdida", 2, {}),
]
TOL = D("1e-22")


def reconcile(frame, total, peak, seen, counts):
    account = frame["account"]
    for e in frame["events"]:
        counts[e["action"]] += 1
    for t in frame["trades"]:
        assert t["id"] not in seen
        seen.add(t["id"])
        assert t["closed"] >= t["opened"] and t["risk"] > 0
        assert abs(t["gross"]-t["spread"]-t["slippage"]-t["fees"]+t["funding"]-t["net"]) < TOL
        total += t["net"]
    open_pnl = sum(p["net"] for p in frame["positions"])
    capital = account["initial"]+total+open_pnl
    high = max(peak, capital)
    assert abs(account["equity"]-capital) < TOL
    assert abs(account["realized"]-total) < TOL
    assert abs(account["gross"]-account["costs"]-account["net"]) < TOL
    assert abs(account["drawdown"]-(1-capital/high)) < TOL
    assert account["closed"] == len(seen) == counts["EXIT"]
    assert sum(frame["stats"]["distribution"]) == len(seen)
    assert sum(frame["stats"]["rejections"].values()) == counts["REJECT"]
    return total, high


def exercise(root, key, minutes, config):
    proc = psutil.Process()
    rss = lambda: round(proc.memory_info().rss/2**20, 2)
    samples = [rss()]
    start, cpu = perf_counter(), process_time()
    digest = sha256()
    with closing(TradeJournal(root/key)) as store, localcontext(ACCOUNTING_CONTEXT):
        s = Session(store, Settings(**config))
        total, peak = D(0), s.cfg.capital
        seen, counts = set(), Counter()
        previous = s.last["time"]
        for step in range(minutes):
            frame = s.step()
            assert frame["time"] == previous+60000 and frame["state"] == "running"
            previous = frame["time"]
            total, peak = reconcile(frame, total, peak, seen, counts)
            if step % 360 == 0:
                samples.append(rss())
        last = s.stop()
        net, _ = reconcile(last, total, peak, seen, counts)
        assert not last["pending"] and not last["positions"]
        assert len(s.analytics.curve) <= 1000 and len(s.recent) <= 80
        assert len(s.markers) <= 500 and len(s.closed) <= 40
        assert all(len(f.history) <= 300 for e in s.scanner.engines.values() for f in e.frames.values())
        assert s.bytes < 256*2**20
        if key == "cierre-con-perdida":
            assert net < 0
        if key == "sin-entradas":
            assert counts["WAIT"] == 5*minutes and not seen
        if key == "rechazos":
            assert counts["REJECT"] and not seen
        elapsed, elapsed_cpu = perf_counter()-start, process_time()-cpu
        samples.append(rss())
        stamp = perf_counter()
        for i, f in enumerate(store.records(s.id)):
            assert i == f["seq"]
            digest.update(json.dumps([f["events"], f["account"]], sort_keys=True, default=str).encode())
        assert i == minutes+1 and last == f
        assert store.curve(s.id, i)[-1][1] == float(last["account"]["equity"])
        verified = perf_counter()-stamp
    return dict(name=key, minutes=minutes, model=s.cfg.model, settings=s.cfg.export(),
                actions=dict(counts), closed=len(seen), funding=str(last["account"]["funding"]),
                loss_count=sum(last["stats"]["distribution"][:2]), net=str(net),
                max_drawdown=str(last["account"]["max_drawdown"]), bars=minutes*5,
                compressed=s.bytes, file_size=store.path.stat().st_size, cpu_s=round(elapsed_cpu, 3),
                duration_s=round(elapsed, 3), verify_s=round(verified, 3), frames=i+1,
                rss_mib=samples, decisions_and_account=digest.hexdigest())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    results = []
    args.output.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(prefix="Agente sintético QA ") as directory:
        for case in CASES:
            row = exercise(Path(directory), *case)
            results.append(row)
            print(row["name"], row["minutes"], "min", row["closed"], "cierres", row["duration_s"],
                  "s", row["file_size"], "bytes", min(row["rss_mib"]), max(row["rss_mib"]), "MiB", flush=True)
            (args.output/"simulaciones.json").write_text(json.dumps(results, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
