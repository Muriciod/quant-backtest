"""Perfilado de CAL-032 solo en directorios temporales y comprobación breve."""
from contextlib import closing
import sys

import pytest

from quant_terminal.discovery.alpha import runtime as base
from quant_terminal.discovery.diagnosis import contract as c
from quant_terminal.discovery.journal import Journal, Limit, acquire

HW = dict(physical=8,logical=16,ram=32000,available=24000,free=42000)
REQUEST = dict(config={},budget=dict(preset="test",accepted=True,trials=360))


@pytest.fixture
def client(tmp_path, monkeypatch):
    from quant_terminal.discovery.diagnosis.runtime import Diagnosis
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    app = Diagnosis(base.default_profile())
    monkeypatch.setattr(base, "hardware", lambda root: HW)
    monkeypatch.setattr(app, "_launch", lambda *_:pytest.fail("No hay permiso para lanzar aquí."))
    return app


def test_two_owners_cannot_write_or_bypass_preflight(client):
    with closing(acquire(client.profile)), pytest.raises(ValueError, match="Otra ventana"):
        client.request("start",REQUEST)
    for budget in (dict(trials=361),dict(accepted=False),dict(preset="pilot"),dict(preset="night")):
        with pytest.raises(ValueError):
            client.request("start",REQUEST | dict(budget=REQUEST["budget"] | budget))
    for config in ({"source":"asd05"}, {"market":3220000}, {"law":"evaluation"}, {"seed":123}):
        with pytest.raises(ValueError):
            client.request("check",dict(config=config,budget=dict(preset="test")))
    assert not client.history()


def test_portable_pilot_offers_only_public_examples_and_summary(client):
    summary = client.request("pilot",{})
    assert not summary["full"] and len(summary["examples"])==17
    assert client.request("example",{"index":0})["control"]["causal"]["viable"]
    assert client.request("share",{"full":False})["result_hash"]==summary["result_hash"]
    for action,payload in (("share",{"full":True}),("example",{"index":354}),("example",{"index":True}),
                           ("example",{"index":-1}),("pilot",{"id":".."})):
        with pytest.raises(ValueError):
            client.request(action,payload)
    assert not client.history()


def test_even_packaged_night_requires_explicit_acceptance_and_unique_journal(client,monkeypatch):
    monkeypatch.setattr(sys,"frozen",True,raising=False)
    spec = c.experiment({}, "night")
    budget = dict(preset="night",trials=c.limits(HW,spec)["trials"],accepted=True)
    with pytest.raises(ValueError,match="nocturna"):
        client.request("start",dict(config=spec,budget=budget))
    log = base.create(client.root,spec,HW,c=c)
    base._commands(log)
    log.append("cancelled",usage=dict(cpu=1,seconds=1,ram=0,peak=1))
    with pytest.raises(ValueError,match="historial"):
        client.request("start",dict(config=spec,budget=budget|dict(confirmed=True)))
    with pytest.raises(ValueError):
        client.request("repeat",dict(id=log.id,accepted=True))
    assert len(client.history()) == 1


def test_limits_and_verified_cancellation_preserve_unfinished_decisions(client,monkeypatch):
    monkeypatch.setattr(client,"_launch",lambda *_:None)
    start = client.request("start",REQUEST)
    assert start["state"]=="queued" and start["progress"]["search"] == [0,360]
    assert start["progress"]["calibration"] == [0,3]
    sid = start["id"]
    with pytest.raises(ValueError):
        client.request("start",REQUEST)
    for action in ("report","inspect","repeat"):
        with pytest.raises(ValueError):
            client.request(action,dict(id=sid))
    assert client.request("cancel",dict(id=sid))["state"] == "stopping"
    log = Journal.load(client.root,sid,True)
    base.transition(log,"completed",usage=base.usage_of(log))
    assert client.request("status",dict(id=sid))["state"] == "cancelled"
    with pytest.raises(ValueError):
        client.request("resume",dict(id=sid))
    log = base.create(client.root,c.experiment({},"test"),HW,c=c)
    base._commands(log)
    log.append("paused",usage=dict(seconds=179,cpu=10,peak=445,ram=0))
    with pytest.raises(ValueError,match="tiempo"):
        client.request("resume",dict(id=log.id))
    assert client.request("status",dict(id=log.id))["state"] == "limited"


def test_charges_survive_unanswered_batch_and_a_second_writer(client):
    from quant_terminal.discovery.diagnosis.runner import Charges
    log = base.create(client.root,c.experiment({},"test"),HW,c=c)
    second = Journal.load(client.root,log.id)
    charges = Charges(log)
    r = dict(size=12,offset=0,duplicates=2,sha="a"*64)
    charges.send(0,0,0,0,r)
    with pytest.raises(ValueError,match="Otra sesión"):
        second.append("test")
    restart = Charges(Journal.load(client.root,log.id,True))
    restart.send(0,0,0,0,r)
    assert restart.counts[0,0].attempts == [24,0,0]
    assert restart.counts[0,0].proposals == [28,0,0]
    with pytest.raises(ValueError):
        restart.send(0,0,0,0,r | dict(sha="b"*64))
    restart.counts[0,0].charge(0,39976,0)
    with pytest.raises(Limit):
        restart.send(0,0,0,0,r)
    with pytest.raises(ValueError):
        restart.send(0,1,0,0,r | dict(size=13))


def test_blind_payload_is_a_copy_of_a_prefix_and_never_transmits_the_key():
    from quant_terminal.discovery.diagnosis.runner import payload
    from quant_terminal.discovery.diagnosis.panels import generate
    from quant_terminal.discovery.multi.campaign import Prices
    from quant_terminal.discovery.diagnosis.engine import REFERENCE
    job = c.jobs("test")[0]
    frames, _ = generate(job["case"], job["market"], "verification")
    import pickle
    data = Prices(job,frames)
    msg = pickle.loads(pickle.dumps(payload(data,job,0,0)))
    prefix, *args = msg
    assert args == ["demo",0,REFERENCE,job["research"],[12,8]]
    assert set(prefix) == {60,240} and prefix[60]["open"].shape == (936,5)
    array = prefix[60]["open"]
    assert array.base is None or memoryview(array.base).nbytes <= 936*5*8


def test_real_workers_resume_and_verify_choices_and_fingerprint(tmp_path,monkeypatch):
    from qa.cal_recovery import run
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    sample = run()
    assert sample["retries"] >= 1 and sample["decisions"] == 3
    assert len(sample["hash"]) == 64
    from quant_terminal.discovery.diagnosis.runtime import Diagnosis
    from test_cal_share import check_session
    app = Diagnosis(base.default_profile())
    check_session(app,app.history()[0]["id"])


def test_pilot_cannot_open_twice_even_after_an_interruption(client,monkeypatch):
    from qa import cal_pilot
    monkeypatch.setattr(cal_pilot,"publication",lambda revision: None)
    app = client
    token, sid = cal_pilot.reserve(app,"a"*40,False)
    assert len(token) == len(sid)==32
    log = Journal.load(client.root,sid,True)
    assert log.meta["config"]["preset"] == "pilot"
    assert len(c.jobs("pilot")) == 354
    with pytest.raises(ValueError):
        cal_pilot.reserve(app,"a"*40,False)
    with pytest.raises(ValueError):
        cal_pilot.reserve(app,"a"*40,True)
    base.transition(log,"interrupted",usage=base.usage_of(log),error="Fallo de proceso.")
    with pytest.raises(ValueError):
        cal_pilot.reserve(app,"a"*40,False)
    next_token, same_id = cal_pilot.reserve(app,"a"*40,True)
    assert token!=next_token and sid==same_id
    assert len(client.history())==1


def test_night_eta_does_not_mix_101100_and_reduced_campaign_times():
    from quant_terminal.discovery.diagnosis.runtime import estimate
    assert estimate("test",40,2,3,[])==20
    assert estimate("night",15,4,2017,[]) is None
    full = dict(kind="supplement_done",receipt={"tier":"full"},usage={"seconds":3500})
    assert estimate("night",3501,20,2017,[full]) is None
    events = [full]+[dict(kind="supplement_done",receipt={"tier":"reduced"},usage={"seconds":3500+i*4})
                    for i in range(1,11)]
    assert estimate("night",3540,30,2017,events)==4*(2017-30)
    assert estimate("night",3540,2017,2017,events) is None
