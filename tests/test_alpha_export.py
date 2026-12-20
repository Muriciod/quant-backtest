"""Exportaciones ASD-04 sin actividad histórica ni registros privados del titular."""
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZipFile

import pytest

from quant_terminal.discovery.alpha import campaign, contract, runtime
from quant_terminal.discovery.alpha import export as exports
from quant_terminal.discovery.journal import Journal, Limit
from quant_terminal.discovery.resources import MIB


@pytest.fixture()
def complete(tmp_path):
    hw = dict(physical=4,logical=8,ram=16384,available=8000,free=20000)
    spec = contract.experiment(dict(source="synthetic"),"test")
    log = runtime.create(tmp_path,spec,hw)
    log.append("running",token="clave-privada",pid=112233,birth=12345)
    log.append("prepared",key="panel",identity=dict(config=spec,hashes={"BTCUSDT":"fake"},versions={"python":"3.11"}))
    log.append("finished",key="b0-0",detail=dict(inputs="original-privado",controls={},bounds=[0,1]),
               performance={},rank=None)
    n = log.meta["budget"]["trials"]
    for i in range(1,n+1):
        key=f"i0-{i}"
        row=dict(rule=dict(number=i,ordinal=i,family="basis"),fold=0,stage="internal",periods=1,
                 reasons=[[0,"Riesgo","risk"]],summaries=[{"metrics":{"net":0}}],windows_sha="demo")
        rank=dict(number=i,family="basis",reason="risk",pruned=True,eligible=False,score=None,net=0)
        log.append("finished",key=key,detail=row,rank=rank,performance={})
    m=dict(net=0,gross=0,fees=0,spread=0,slippage=0,funding=0,adverse=0,drawdown=0,count=0,reference=0)
    log.append("finished",key="e0",detail=dict(windows=[dict(metrics=m,trades=[],decisions=["efectivo"])]),
               rank=None,performance={})
    summary=dict(decision=dict(candidate=False,failed=[]),calibration={},stats=dict(totals=dict(pruned=n,eligible=0,predictions=0),
                 reasons={"risk":n},first={"risk":n}),outer=[m],selected=[None],evaluated=n,explanation="Efectivo.")
    log.append("report",key="report",detail=summary)
    log.append("completed",fingerprint=campaign.fingerprint(log),match=None,error="ruta-privada")
    return Journal.load(tmp_path,log.id,verify=True)


def test_offline_exports_are_distinct_indexed_and_reused(complete):
    for full in (False,True):
        r=exports.export(complete,full)
        path=Path(r["path"])
        assert path.stat().st_size==r["bytes"]
        assert exports.export(complete,full)==r
        assert r["result_hash"]==campaign.fingerprint(complete)
        with ZipFile(path) as z:
            names = z.namelist()
            index=dict(line.split("  ",1)[::-1] for line in z.read("SHA256SUMS").decode().splitlines())
            assert len(names)==len(index)+1 and set(names)==set(index)|{"SHA256SUMS"}
            for name,h in index.items():
                raw=z.read(name)
                assert sha256(raw).hexdigest()==h
                for secret in (b"clave-privada",b"original-privado",b"ruta-privada",b'"pid"',b'"token"'):
                    assert secret not in raw
            assert index["recipe.json"]==contract.RECIPE_SHA
            assert "informe.html" in names and "informe.md" in names
            assert ("events.jsonl" in names)==full and ("detail/b0-0.json" in names)==full
            assert "detail/e0.json" in names
            assert len(z.read("summary.csv").splitlines())==complete.meta["budget"]["trials"]+1
            trials=[json.loads(line) for line in z.read("trials.jsonl").splitlines()]
            assert len(trials)==complete.meta["budget"]["trials"]
            assert ("summaries" in trials[0])==full
    assert len(list(complete.path.parent.glob("*.zip")))==2


def test_archive_damage_is_not_overwritten(complete):
    path=Path(exports.export(complete,False)["path"])
    with path.open("ab") as f:
        f.write(b"alterado")
    with pytest.raises(ValueError):
        exports.export(complete,False)
    assert path.read_bytes().endswith(b"alterado")


def test_quota_counts_every_neighbor_and_protects_reserve(complete,monkeypatch):
    complete.meta["budget"]["output"]=1
    prior=complete.path.with_suffix(".old")
    prior.write_bytes(b"x"*MIB)
    with pytest.raises(Limit):
        exports.export(complete,False)
    complete.meta["budget"]["output"]=1024
    monkeypatch.setattr(exports.shutil,"disk_usage",lambda p:SimpleNamespace(free=8192*MIB))
    with pytest.raises(Limit):
        exports.export(complete,True)
    assert not list(prior.parent.glob("*.part")) and not list(prior.parent.glob("*.zip"))
    assert prior.stat().st_size==MIB


def test_failed_or_unsealed_export_is_never_visible(complete,monkeypatch):
    def fail(files,data):
        files.writestr("partial.txt","fallo")
        raise OSError("Disco")
    monkeypatch.setattr(exports.report,"write_report",fail)
    with pytest.raises(OSError):
        exports.export(complete,True)
    assert not list(complete.path.parent.glob("*.zip")) and not list(complete.path.parent.glob("*.part"))
    complete.events.pop()
    with pytest.raises(ValueError):
        exports.export(complete,False)
