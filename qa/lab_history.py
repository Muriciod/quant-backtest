"""Integración histórica acotada. No admite otro período, fuente, presupuesto o regla."""
from contextlib import closing
from decimal import Decimal as D
from time import perf_counter, process_time
import psutil

from quant_terminal.discovery.workers import initialize
from quant_terminal.discovery.journal import acquire, ids, Journal
from quant_terminal.discovery.config import digest
from quant_terminal.discovery.lab import engine, plan, data, templates, report, study

ROOT = data.ROOT/"qa"
TESTS = (
    ("flow_activity", "day", 15, ["BTC"], "rule"),
    ("flow_activity", "day", 15, ["BTC"], "logit"),
    ("vwap_pullback", "day", 60, ["ETH"], "ridge"),
    ("swing_trend", "swing", 60, ["BTC","ETH","NEAR","AVAX","LINK"], "rule"),
    ("momentum", "swing", 240, ["AVAX"], "tree"),
    ("donchian", "swing", 1440, ["LINK"], "rule"),
    ("flow_activity", "scalp", 5, ["ETH"], "rule"),
    ("compression", "scalp", 1, ["NEAR"], "rule"),
)


def replay_one(session):
    """Reproduce el primer interior en el trabajador real, sin agenda, selección ni exterior."""
    job = session.events[1]["job"]
    detail = session.detail("j0")
    detail.pop("seconds")
    assert job["rule"]["assets"] == ["BTC"] and job["rule"]["step"] == 15
    options = dict(source="historical", mode="local", trials=1, seconds=300, cpu=300,
                   workers=1, storage=128, ram=1024, assets=["BTC"], steps=[15], styles=["day"])
    log = study.create(ROOT, options, replay=dict(expected=digest(detail), job=job))
    runner = study.Study(log, lambda: "", lambda _: None)
    runner.run()
    loaded = study.load(ROOT, log.id, True)
    assert runner.phase == "completed" and runner.attempts == 1, loaded.events[-1]
    assert set(loaded.slots) == {"i1"} and loaded.slots["i1"]["row"]["economic_sha"] == digest(detail)
    assert all(e.get("stage") != "outer" for e in loaded.events)
    for full in (False, True):
        assert report.verify(report.export(loaded, full))["full"] is full
    print("Reproducción interior verificada", digest(detail), flush=True)


def main():
    with closing(acquire(ROOT)):
        used = sum(e["kind"] == "charge" for sid in ids(ROOT) for e in Journal.load(ROOT, sid, True).events)
        if used+len(TESTS)+1 > 100:
            raise ValueError("Agotado el presupuesto de integración.")
        env = initialize(1, False)
        session = Journal.create(ROOT, dict(source=data.MANIFEST, env=env, budget=dict(storage=512)))
        sim = engine.Simulator("historical")
        assert sim.end == data.stamp(2024) and not sim.outer
        for i, (name, style, step, assets, model) in enumerate(TESTS):
            rule = templates.make(name, style, step) | dict(assets=assets)
            job = plan.basic(plan.DEFAULT, rule) | dict(model=model)
            session.append("charge", ordinal=i, job=job)
            before, cpu = perf_counter(), process_time()
            result = sim.run(job)
            for side in ("trades","adverse_trades"):
                last = 0
                for t in result[side]:
                    assert last < t["entry"] and sim.start <= t["signal"] < t["entry"] <= t["exit"] < sim.end
                    last = t["exit"]
                    assert all(t["entry"] < p["at"] <= last for p in t["payments"])
                    assert abs(D(t["gross"])+D(t["funding"])-sum(D(t[k]) for k in
                        ("fees","slippage","spread","penalty","net"))) < D("1e-15")
            assert all(f["last_label"] < f["first_test"] for f in result["fits"] if "last_label" in f)
            session.append("finished", key=f"j{i}", detail=result, seconds=perf_counter()-before,
                           cpu=process_time()-cpu, memory=psutil.Process().memory_info().rss//2**20)
            print(i, name, step, model, result["base"]["count"], result["base"]["rate"],
                  round(result["seconds"], 3), session.events[-1]["memory"], flush=True)
        session.append("completed", fingerprint=session.result_hash)
        assert Journal.load(ROOT, session.id, True).result_hash == session.result_hash
        replay_one(session)
        print("Huellas", session.result_hash, "Cargos acumulados", used+len(TESTS)+1)


if __name__ == "__main__":
    main()
