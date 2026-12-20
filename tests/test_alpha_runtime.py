"""Límites prospectivos. Nunca se abre una entrada histórica."""
import pytest

from quant_terminal.discovery.alpha import contract as c, runtime as rt, campaign
from quant_terminal.discovery.journal import Limit

HW = dict(physical=8, logical=16, ram=32768, available=12000, free=20000)
REAL = dict(source="asd04")
DEMO = dict(source="synthetic",scenario="iid")
TEST = dict(preset="test",accepted=True)


def test_recipe_and_budget():
    spec = c.experiment(REAL,"night")
    b = c.limits(HW,spec)
    assert b["threads"]==1 and b["workers"]==4 and b["ram"]==8400
    assert b["seconds"]==28800 and b["cpu"]==86400
    assert 7200<b["trials"]==3*sum(c.batches(spec))<=120000
    assert c.limits(HW,c.experiment(REAL,"intensive"))["seconds"]==86400
    assert c.limits(HW,c.experiment(DEMO,"test"))["seconds"]==900
    for hw in (dict(free=b["output"]+8191),dict(available=1200)):
        with pytest.raises(ValueError):
            c.limits(HW|hw,spec)


@pytest.mark.parametrize("bad",[{"year":2025},{"source":"asd03"},{"root":"2021-2025"},{"assets":["NEAR"]},
    {"seed":1},{"design":"mirror"},{"scenario":"iid"},{"end":"2023-01-02"},{"interval":"1m"}])
def test_no_extension_even_with_fake_paths(bad):
    with pytest.raises(ValueError):
        c.experiment(REAL|bad,"night")


def test_no_historical_assembly_from_development_session():
    with pytest.raises(ValueError,match="EXE"):
        campaign.assemble(c.experiment(REAL,"night"))


def test_preflight_names_missing_local_files(tmp_path,monkeypatch):
    from quant_terminal.discovery.alpha import inputs
    from quant_terminal.discovery.futures import sources
    monkeypatch.setattr(sources,"data_root",lambda:tmp_path)
    with pytest.raises(ValueError,match="manifest.json"):
        inputs.preflight()
    item = sources.Month("BTC","klines","2021-01")
    monkeypatch.setattr(sources,"manifest",lambda *args:{item:{"archive":{}}})
    with pytest.raises(ValueError,match="klines-BTCUSDT-1h-2021-01.zip.CHECKSUM"):
        inputs.preflight()


def test_profiles_and_explicit_confirmation(tmp_path):
    app = rt.Alpha(tmp_path)
    for p in [dict(config=REAL,budget=TEST), dict(config=REAL,budget=dict(preset="balanced",accepted=True)),
              dict(config=DEMO,budget=dict(preset="intensive",accepted=True)),
              dict(config=DEMO,budget=dict(preset="night")),dict(config=DEMO,budget=TEST|{"workers":8})]:
        with pytest.raises(ValueError):
            app.request("start",p)
    assert not app.history()


def test_scale_and_retry_limit():
    charges = campaign.Charges()
    for f in range(3):
        for _ in range(40000):
            charges.charge(f,1,2)
        with pytest.raises(Limit):
            charges.charge(f,1,0)
        with pytest.raises(Limit):
            charges.charge(f,0,1)
    assert sum(charges.attempts)==120000 and sum(charges.proposals)==240000
    with pytest.raises(Limit):
        charges.charge(0,1,0)


def test_phase_guard_reserves_close():
    b=c.limits(HW,c.experiment(REAL,"night"))
    u=dict(cpu=1,seconds=1,ram=300,available=2000,free=9000,age=1)
    c.guard(u,b,"explore")
    for bad in (dict(cpu=b["cpu"]),dict(seconds=28800),dict(ram=9000),dict(available=1000),dict(free=8193),dict(age=900)):
        with pytest.raises(Limit):
            c.guard(u|bad,b,"explore")
    for phase in ("explore","adapt","audit"):
        with pytest.raises(Limit):
            c.guard(u|dict(seconds=b["seconds"]-b["close"]),b,phase)
    c.guard(u|dict(seconds=b["seconds"]-b["close"]),b,"report")


def test_preflight_freezes_scale_for_resumes_and_replicas(tmp_path):
    spec = c.experiment(REAL,"night")
    for workers in range(1,5):
        b = c.limits(HW|dict(physical=workers),spec)
        assert b["trials"]==27000*workers==3*sum(c.batches(spec,b["scale"]))
        assert 0<c.projection(b)<=b["trials"]
    assert c.limits(HW,c.experiment(REAL,"intensive"))["trials"]==119700
    assert c.limits(HW,c.experiment(DEMO,"balanced"))["trials"]==25200
    for p,n in (("test",540),("balanced",1080),("night",1080)):
        assert c.limits(HW,c.experiment({"source":"calibration"},p))["trials"]==n


def test_supplement_reclaims_time_only_for_registered_synthetics(tmp_path,monkeypatch):
    from quant_terminal.discovery.alpha import diagnostic, runner
    from time import monotonic
    log=rt.create(tmp_path,c.experiment(DEMO,"night"),HW)
    b=log.meta["budget"]
    log.append("queued",token="a"*32,limits=b,usage=rt.usage_of(log))
    r=runner.Runner(log,monotonic())
    times=iter([200,20,20])
    def measure():
        r.usage.update(seconds=c.remaining(b,"supplement")-next(times))
    monkeypatch.setattr(r,"_measure",measure)
    calls=[]
    def made_up(seed,scenario):
        calls.append((seed,scenario))
        return dict(modes=dict(adaptive=dict(scenario=scenario,candidate=False,favorable=0,cash=3)))
    monkeypatch.setattr(diagnostic,"run",made_up)
    original=campaign.fingerprint(log)
    assert r._supplement()["completed"]==r._supplement()["completed"]==1
    assert calls==[(3041000,"iid")] and original==campaign.fingerprint(log)


def test_calendar_is_half_open_and_rejects_mixed_inputs():
    from quant_terminal.discovery.futures.sources import Month, _root
    from pathlib import Path
    from quant_terminal.discovery.adaptive.contract import first, HOUR
    for period in ("2020-12","2023-01","2024-01","2025-01","2026-01","2021-01/2025"):
        with pytest.raises(ValueError):
            Month("BTC","klines",period)
    for name in ("2025","OI-01","L2I-01","2023"):
        with pytest.raises(ValueError):
            _root(Path.home()/name/"2021")
    for fold,day in enumerate(("2021-10-03","2022-01-31","2022-06-03")):
        inner=c.windows("history",fold)
        assert (first("history")+inner[0][0]*HOUR).date().isoformat()==day
        assert all(b-a==720 for a,b in inner[:-1])
