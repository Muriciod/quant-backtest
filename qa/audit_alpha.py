"""Una campaña ficticia corta en perfil temporal y cotejo independiente de ambos archivos."""
from collections import Counter
from decimal import localcontext
from hashlib import file_digest
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from zipfile import ZipFile

from quant_terminal.discovery.alpha import runtime
from quant_terminal.discovery.config import digest
from quant_terminal.discovery.journal import Journal
from .audit_night import account, rows


def check(log,path,full):
    counts = Counter()
    with ZipFile(path) as archive, localcontext() as ctx:
        ctx.prec = 48
        sums = archive.read("SHA256SUMS").decode("ascii").splitlines()
        names = archive.namelist()
        assert len(names)==len(set(names))==len(sums)+1
        pending = set(names)-{"SHA256SUMS"}
        for entry in sums:
            expected,name = entry.split("  ",1)
            pending.remove(name)
            with archive.open(name) as stream:
                assert file_digest(stream,"sha256").hexdigest()==expected
        assert not pending
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["full"]==full and manifest["chain"]==log.head
        assert manifest["result_hash"]==log.events[-1]["fingerprint"]
        if full:
            chain = log.id
            with archive.open("events.jsonl") as events:
                for raw,source in zip(events,log.events,strict=True):
                    e = json.loads(raw)
                    assert e["seq"]==source["seq"] and not {"token","birth","pid","pids"} & e.keys()
                    chain = digest([chain,e])
            assert chain==manifest["export_chain"]
        summaries = {r["key"]:r for r in rows(archive,"summary.csv")}
        with archive.open("trials.jsonl") as trials:
            for raw in trials:
                row = json.loads(raw)
                key = row.pop("key")
                assert row.pop("sha256")==log.slots[key]["sha"]
                original = log.detail(key)
                if not full:
                    original.pop("summaries")
                assert original==row
                assert int(summaries.pop(key)["number"])==row["rule"]["number"]
                counts["trials"] += 1
        assert not summaries and counts["trials"]==log.meta["budget"]["trials"]
        for key,e in log.slots.items():
            if e.get("rank") or e["kind"] not in ("finished","proposed"):
                continue
            if not full and key[0] not in "ef":
                continue
            original = log.detail(key)
            actual = json.loads(archive.read(f"detail/{key}.json"))
            if key.startswith("b"):
                original.pop("inputs")
                for k in ("reference","passive"):
                    for s in ("base","adverse"):
                        counts["control"] += account(actual["controls"][k][s],s=="adverse")
            assert original==actual
            if key[0] in "efa":
                for w in actual["windows"]:
                    counts["base"] += account(w)
                    counts["adverse"] += account(w["stress"],True)
                if key[0] in "ef":
                    trades = list(rows(archive,f"trades/{key}.csv"))
                    for r,t in zip(trades,(t for w in actual["windows"] for t in w["trades"]),strict=True):
                        assert (r["asset"],r["qty"],r["net_usdt"])==(t["asset"],t["qty"],t["net"])
                    counts["csv"] += len(trades)
        counts["files"] = len(names)
    return dict(counts)


def run(folder):
    os.environ["LOCALAPPDATA"] = str(folder)
    app = runtime.Alpha(runtime.default_profile())
    assert app.root.is_relative_to(folder)
    sid = app.request("start",dict(config=dict(source="synthetic",scenario="positive",seed=3048830),
                                   budget=dict(preset="test",accepted=True)))["id"]
    deadline = monotonic()+180
    while (s:=app.request("status",dict(id=sid)))["state"] in runtime.ACTIVE:
        if monotonic()>deadline:
            app.request("cancel",dict(id=sid))
            raise TimeoutError("Prueba ficticia fuera de plazo.")
        sleep(.25)
    assert s["state"]=="completed",s["error"]
    log = Journal.load(app.root,sid,verify=True)
    result = dict(seed=s["config"]["seed"],usage=s["usage"],journal_bytes=log.path.stat().st_size,
                  fingerprint=s["result_hash"])
    for full in (False,True):
        before = monotonic()
        data = app.request("export",dict(id=sid,full=full))
        elapsed = monotonic()-before
        assert data==app.request("export",dict(id=sid,full=full))
        start = monotonic()
        counts = check(log,data["path"],full)
        result["full" if full else "report"] = dict(counts=counts,bytes=data["bytes"],
                                                     export_s=elapsed,check_s=monotonic()-start)
    assert len(list(app.root.glob("*.zip")))==2
    return result


if __name__=="__main__":
    assert __debug__
    with TemporaryDirectory(prefix="ASD04-") as temp:
        print(json.dumps(run(Path(temp)),allow_nan=False))
