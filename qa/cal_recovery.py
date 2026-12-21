"""Prueba de escritorio sin red. Solo una raíz temporal vacía y el perfil breve."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory, gettempdir
from time import monotonic, sleep
from unittest.mock import patch

import psutil

from quant_terminal.discovery.alpha import runtime as base
from quant_terminal.discovery.diagnosis import runner, runtime
from quant_terminal.discovery.journal import acquire


def until(client,sid,condition):
    end = monotonic()+175
    while monotonic()<end:
        row = client.request("status", dict(id=sid))
        if condition(row):
            return row
        if row["state"] in ("failed","cancelled","limited","completed"):
            raise AssertionError(row)
        sleep(.05)
    raise AssertionError("La comprobación excedió el tiempo.")


def run():
    profile = base.default_profile()
    assert profile.is_relative_to(Path(gettempdir()).resolve()) and not profile.exists()
    client = runtime.Diagnosis(profile)
    results, stats = [], []
    for workers in (1,2):
        row = client.request("start",dict(config=dict(workers=workers),
                             budget=dict(preset="test",accepted=True,trials=360)))
        sid = row["id"]
        if workers==2:
            until(client,sid,lambda r:r["progress"]["search"][0]>0)
            client.request("pause",dict(id=sid))
            a = until(client,sid,lambda r:r["state"]=="paused")
            assert a["progress"]["search"][0] < 360 and a["attempts"]>0
            client.request("resume",dict(id=sid))
            until(client,sid,lambda r:r["state"]=="running" and r["attempts"]>a["attempts"]
                  and r["attempts"]>r["progress"]["search"][0])
            owner = base._last(client._load(sid),"running")
            process = psutil.Process(owner["pid"])
            assert process.create_time()==owner["birth"] and process.cmdline()[-3:-1]==["--cal-worker",sid]
            children = process.children()
            assert children
            process.terminate()
            process.wait(15)
            assert not psutil.wait_procs(children,timeout=20)[1]
            b = until(client,sid,lambda r:r["state"]=="interrupted")
            assert b["attempts"]>=a["attempts"] and b["usage"]["seconds"]>=a["usage"]["seconds"]
            client.request("resume",dict(id=sid))
        last = until(client,sid,lambda r:r["state"]=="completed")
        result = client.request("verify",dict(id=sid))
        assert result["progress"]["calibration"]==[3,3] and result["progress"]["search"]==[360,360]
        assert result["progress"]["report"]==[1,1]
        log = client._load(sid,True)
        report = client.request("report",dict(id=sid))
        assert all(report[k]==v for k,v in runner.verify(log).items())
        results.append((runner.records(log),last["result_hash"]))
        stats.append(dict(workers=last["budget"]["workers"],attempts=last["attempts"],
                          bytes=last["bytes"],usage=last["usage"]))
    assert stats[0]["attempts"]==360 and results[0]==results[1]
    with closing(acquire(profile)):
        assert len(client.history())==2
    return dict(retries=stats[1]["attempts"]-360, decisions=len(results[0][0]),hash=results[0][1],stats=stats)


if __name__=="__main__":
    import os
    with TemporaryDirectory() as path,patch.dict(os.environ,LOCALAPPDATA=path):
        print(run())
