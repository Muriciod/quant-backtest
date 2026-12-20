"""Guardas del investigador independiente. Ningún ensayo abre originales."""
import csv
import json
from time import monotonic, sleep
from zipfile import ZipFile

import psutil
import pytest

from quant_terminal.discovery.adaptive import campaign, runtime as rt
from quant_terminal.discovery.adaptive.contract import experiment
from quant_terminal.discovery.journal import Journal, Limit, acquire
from quant_terminal.discovery.status import usage_of

HW = dict(physical=8, logical=16, ram=32768, available=12000, free=20000)
FAKE = experiment({"source":"fictitious","scenario":"iid","seed":12877})
REAL = experiment({"source":"asd03"})
QUICK = dict(profile="balanced",preset="test")


@pytest.mark.parametrize("profile,workers",[("saving",1),("balanced",2),("intensive",4)])
def test_capacity_is_recomputed_per_launch(profile,workers):
    limits = rt.limits(HW,REAL,dict(profile=profile,preset="night"))
    assert limits["workers"]==workers and limits["threads"]==1 and limits["ram"]==8400
    assert limits["seconds"]==28800 and limits["storage"]==1536
    hw = HW | dict(available=3000)
    assert rt.limits(hw,FAKE,dict(profile=profile,preset="test"))["workers"]==1
    assert rt.limits(HW|dict(ram=8192),REAL,dict(profile=profile,preset="balanced"))["ram"]==4096


@pytest.mark.parametrize("hw,options",[
    (dict(available=2300),{}),(dict(free=16383),{}),({},dict(preset="test")),
    ({},dict(threads=2)),({},dict(preset="other")),({},dict(profile="custom")),
    ({},dict(workers=8)),({},dict(profile=[])),({},dict(seconds=1))])
def test_history_cannot_override_caps(hw,options):
    with pytest.raises(ValueError):
        rt.limits(HW|hw,REAL,dict(profile="balanced",preset="night")|options)


def test_recover_charges_missing_heartbeat_and_preserves_attempt(tmp_path):
    log = rt.create(tmp_path,FAKE,HW,QUICK)
    log.append("queued",token=log.id,limits=log.meta["budget"],usage=usage_of(log))
    log.append("running",pid=1,birth=-1,usage=dict(cpu=9,seconds=4,peak=112,ram=90))
    j = next(campaign.plan(log))[0]
    campaign.dispatch(log,j,usage_of(log),log.id)
    recovered = rt.prior(log)
    assert recovered["cpu"]>=99 and recovered["seconds"]>=34 and recovered["peak"]==112
    assert rt.snapshot(log)["abandoned"]==1
    log.append("paused",usage=recovered)
    assert rt.prior(log)==recovered and next(campaign.plan(log))[0]==j


@pytest.mark.parametrize("patch,message",[
    (dict(seconds=28500),"activo"),(dict(cpu=84900),"CPU"),(dict(ram=8500),"RAM"),
    (dict(free=8220),"disco"),(dict(available=1000),"memoria"),(dict(age=181),"tiempo")])
def test_each_guard_stops_before_final_reserve(patch,message):
    lim = rt.limits(HW,REAL,dict(profile="balanced",preset="night"))
    usage = dict(cpu=22,seconds=4,peak=500,ram=120,free=12000,available=12000,age=0)
    with pytest.raises(Limit,match=message):
        rt.guard(usage|patch,lim,0)
    assert rt.guard(usage,lim,0) is None


def test_balanced_pauses_and_test_never_refills_time():
    u = dict(cpu=10,seconds=7200,peak=1800,ram=120,free=12000,available=12000,age=0)
    b = rt.limits(HW,FAKE,QUICK)
    with pytest.raises(Limit):
        rt.guard(u|dict(seconds=900),b,0)
    longer = rt.limits(HW,REAL,QUICK|dict(preset="balanced"))
    assert rt.guard(u,longer,0)=="paused"
    assert rt.guard(u,longer,7200) is None


def test_queue_token_excludes_double_writer_and_guards_controls(tmp_path,monkeypatch):
    d = rt.Night(tmp_path/"discovery")
    monkeypatch.setattr(rt,"launch",lambda *args:None)
    payload = dict(config=FAKE,budget=QUICK)
    waiting = d.request("start",payload)
    assert waiting["state"]=="queued" and waiting["progress"]==0
    with pytest.raises(ValueError):
        d.request("start",payload)
    sid = waiting["id"]
    with pytest.raises(ValueError):
        d.request("resume",dict(id=sid))
    with pytest.raises(ValueError):
        d.request("export",dict(id=sid))
    assert d.request("pause",dict(id=sid))["state"]=="pausing"
    assert d.request("cancel",dict(id=sid))["state"]=="stopping"
    assert rt.coordinate(d,sid,"a"*32)!=0
    with pytest.raises(ValueError):
        d.request("status",dict(id="../bad"))
    assert d.request("history",{})["items"][0]["id"]==sid


def test_active_integrity_check_never_scans_all_blobs_under_one_read_lock(tmp_path,monkeypatch):
    d = rt.Night(tmp_path/"discovery")
    monkeypatch.setattr(rt,"launch",lambda *args:None)
    log = rt.create(d.root,FAKE,HW,QUICK)
    log.append("finished",key="e0",stage="external",fold=0,row={},detail=dict(synthetic=1))
    log.append("queued",token=log.id,limits=log.meta["budget"],usage=usage_of(log))
    checked = []
    read,load = rt.Journal.detail,rt.Journal.load
    def detail(self,key):
        checked.append(key)
        return read(self,key)
    def scan(root,sid,verify=False):
        assert not verify, "No bloquear al escritor mientras se descomprime el diario"
        return load(root,sid)
    monkeypatch.setattr(rt.Journal,"load",staticmethod(scan))
    monkeypatch.setattr(rt.Journal,"detail",detail)
    current = d.request("verify",dict(id=log.id))
    assert current["state"]=="queued" and checked==["e0"] and "decision" not in current


def test_no_results_without_seal_or_full_replay(tmp_path):
    d = rt.Night(tmp_path/"discovery")
    log = rt.create(d.root,FAKE,HW,QUICK)
    log.append("finished",key="e0",stage="external",fold=0,row=dict(metrics=dict(net=.91),stage="external"))
    log.append("cancelled",error="Interrumpida")
    for action in ("status","history","verify"):
        item = d.request(action,{} if action=="history" else {"id":log.id})
        assert "metrics" not in str(item) and "result_hash" not in str(item)
    for action in ("export","repeat","resume","report"):
        with pytest.raises(ValueError):
            d.request(action,dict(id=log.id))


def test_wrong_owner_and_unknown_inputs_fail_closed(tmp_path):
    d = rt.Night(tmp_path/"discovery")
    owner = acquire(d.profile)
    try:
        with pytest.raises(ValueError):
            d.request("start",dict(config=FAKE,budget=QUICK))
    finally:
        owner.close()
    for kwargs in (dict(source="asd03",seed=5151),dict(source="asd03",fees=0),dict(source="asd02")):
        with pytest.raises(ValueError):
            d.request("start",dict(config=kwargs,budget=QUICK))
    assert d.request("history",{})["total"]==0


def test_checkpoint_replays_only_committed_barriers(tmp_path):
    from quant_terminal.discovery.adaptive.runner import checkpoint

    log = rt.create(tmp_path,FAKE,HW,QUICK)
    log.append("queued",token=log.id,limits=log.meta["budget"],usage=usage_of(log))
    flow = campaign.plan(log)
    jobs = next(flow)
    for job in reversed(jobs):
        campaign.dispatch(log,job,usage_of(log),log.id)
        control = {k:{s:{"metrics":{"net":0},"curve":[]} for s in ("base","adverse")}
                   for k in ("reference","passive","cash")}
        campaign.commit(log,job,control,usage_of(log),compact=True)
    pending = next(flow)
    campaign.dispatch(log,pending[0],usage_of(log),log.id)
    loaded = Journal.load(tmp_path,log.id,verify=True)
    head = loaded.head
    assert checkpoint(loaded) is False and loaded.head==head
    order = loaded.slots["p0-0"]["rules"]
    order.reverse()
    with pytest.raises(ValueError):
        checkpoint(loaded)
    order.reverse()
    loaded.events[-1]["task_sha"] = "changed"
    with pytest.raises(ValueError):
        checkpoint(loaded)


def test_cli_rejects_wrong_slot_and_does_not_create_directories(tmp_path):
    d = rt.Night(tmp_path/"discovery")
    assert rt.coordinate(d,".","invalid")!=0
    assert list(tmp_path.iterdir())==[]


def wait(d,sid,test):
    deadline = monotonic()+160
    while monotonic()<deadline:
        row = d.request("status",dict(id=sid))
        if test(row):
            return row
        assert row["state"] in rt.ACTIVE, (row["state"],row.get("error"))
        sleep(.15)
    pytest.fail("Tiempo agotado en la prueba de proceso independiente.")


def test_one_and_two_processes_resume_same_interrupted_batch_and_match(tmp_path,monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    d = rt.Night(rt.default_profile())
    sid = d.request("start",dict(config=FAKE,budget=QUICK))["id"]
    try:
        first = wait(d,sid,lambda r:r["done"]>0 and r["pending"]>0)
        assert first["budget"]["workers"] in (1,2) and "decision" not in first
        log = Journal.load(d.root,sid)
        running = rt._last(log,"running")
        coordinator = psutil.Process(running["pid"])
        assert coordinator.create_time()==running["birth"] and "--night" in coordinator.cmdline()
        assert sid in coordinator.cmdline() and log.path.is_relative_to(tmp_path)
        pool = [psutil.Process(i) for i in rt._last(log,"workers")["pids"]]
        coordinator.kill()
        coordinator.wait(10)
        assert not psutil.wait_procs(pool,10)[1]
        old = wait(d,sid,lambda r:r["state"]=="interrupted")
        d.request("resume",dict(id=sid))
        wait(d,sid,lambda r:r["done"]>old["done"])
        d.request("pause",dict(id=sid))
        paused = wait(d,sid,lambda r:r["state"]=="paused")
        assert paused["usage"]["cpu"]>=old["usage"]["cpu"]+60
        assert paused["usage"]["seconds"]>=old["usage"]["seconds"]+30
        assert paused["attempts"]>=old["attempts"]
        d = rt.Night(rt.default_profile())
        d.request("resume",dict(id=sid))
        end = wait(d,sid,lambda r:r["state"]=="completed")
        assert end["progress"]==1 and end["done"]==120 and end["work"]==135
        assert end["decision"]["outcome"]=="loss" and not end["decision"]["candidate"]
        other = d.request("repeat",dict(id=sid,budget=QUICK|{"profile":"saving"}))["id"]
        assert other!=sid
        replica = wait(d,other,lambda r:r["state"]=="completed")
        assert replica["match"] and replica["result_hash"]==end["result_hash"]
        a,b = [Journal.load(d.root,key,verify=True) for key in (sid,other)]
        assert campaign.fingerprints(a)==campaign.fingerprints(b)
        assert campaign.results(a)==campaign.results(b)
        assert len(d.history())==2
        summary = d.request("report",dict(id=sid))
        assert summary["counts"]["proposals"]==120 and summary["stats"]["funnel"]==[120,77,5,1]
        assert summary["selected"]==[None,5249,None]
        assert len(summary["rows"])==123 and summary["abandoned"]==summary["attempts"]-135
        examples = d.request("samples",dict(id=sid))
        assert len(examples)==3
        assert all("trade" not in d.request("decision",dict(id=sid,**s)) for s in examples)
        assert d.request("funded",dict(id=sid,key="e0",settings={"days":2}))["state"]=="pending"
        with pytest.raises(ValueError):
            d.request("funded",dict(id=sid,key="i0-1"))
        bundle = d.request("export",dict(id=sid))
        with ZipFile(bundle["path"]) as archive:
            assert archive.testzip() is None
            assert {"manifest.json","summary.csv","informe.html","informe.md","report.json","audit.json"}<=set(archive.namelist())
            assert b"https://" not in archive.read("informe.html")
            assert b"token" not in archive.read("audit.json")
            assert "inputs" not in json.loads(archive.read("detail/b0-0.json"))
            assert "SHA256SUMS" in archive.namelist()
            from qa.audit_night import verify_export
            verify_export(archive)
            rows = list(csv.DictReader(archive.read("summary.csv").decode("utf-8-sig").splitlines()))
            assert len(rows)==summary["counts"]["base"]
            for i in range(3):
                assert next(r["net_usdt"] for r in rows if r["key"]==f"e{i}")==summary["outer"][i]["net_usdt"]
    finally:
        for item in d.history():
            if item["state"] in rt.ACTIVE:
                d.request("cancel",dict(id=item["id"]))
                wait(d,item["id"],lambda r:r["state"] not in rt.ACTIVE)


def test_synthetic_readiness_is_offline_and_free_of_side_effects(tmp_path,monkeypatch):
    from quant_terminal.discovery.futures import sources
    monkeypatch.setattr(sources,"history",lambda *a:pytest.fail("Consulta de mercado"))
    monkeypatch.setattr(sources,"available",lambda *a:pytest.fail("Inventario de mercado"))
    d = rt.Night(tmp_path/"discovery")
    opts = d.request("options",{})
    assert opts["grammar"]==5600 and opts["assets"]==["BTC","ETH","NEAR","AVAX","LINK"]
    assert opts["costs"]["base"]["fee"]==5
    assert opts["allowed"]==["1h","4h"] and opts["excluded"]==["15m","5m"]
    assert opts["maximum"]==28800 and opts["cpu"]==86400
    preview = d.request("check",dict(config=FAKE,budget=QUICK))
    assert preview["trials"]==120 and preview["budget"]["workers"]<=2
    assert preview["end"]=="2000-03-04" and preview["start"]=="2000-01-01"
    assert preview["budget"]["threads"]==1 and not list(tmp_path.iterdir())
    with pytest.raises(ValueError):
        d.request("check",dict(config=REAL,budget=QUICK))


def test_session_guard_enforces_remaining_budget_in_resumes(tmp_path,monkeypatch):
    d = rt.Night(tmp_path/"discovery")
    monkeypatch.setattr(rt,"launch",lambda *args:pytest.fail("No se debe reiniciar el presupuesto"))
    log = rt.create(d.root,FAKE,HW,QUICK)
    log.append("paused",usage=dict(cpu=30,seconds=899,peak=112,ram=0))
    with pytest.raises(ValueError,match="presupuesto"):
        d.request("resume",dict(id=log.id,budget=QUICK|{"preset":"night"}))
    with pytest.raises(ValueError,match="activo"):
        d.request("resume",dict(id=log.id))
    blocked = d.request("status",dict(id=log.id))
    assert blocked["state"]=="limited" and blocked["usage"]["seconds"]==899


@pytest.mark.parametrize("suffix",["-journal","-wal","-shm"])
def test_transient_sqlite_file_may_vanish_but_must_not_redirect(tmp_path,monkeypatch,suffix):
    from pathlib import Path
    from quant_terminal.discovery.journal import _check_files

    path = tmp_path/"log.sqlite3"
    path.touch()
    sibling = Path(str(path)+suffix)
    resolve = Path.resolve
    # Windows puede devolver un prefijo distinto al resolver un archivo recién borrado.
    monkeypatch.setattr(Path,"resolve",lambda p,*a,**kw:
        tmp_path.parent/p.name if p==sibling and not p.exists() else resolve(p,*a,**kw))
    _check_files(path)
    target = tmp_path/"protected"
    target.write_bytes(b"intacto")
    sibling.hardlink_to(target)
    with pytest.raises(ValueError,match="redirigido"):
        _check_files(path)
    assert target.read_bytes()==b"intacto"


def test_first_replica_difference_uses_dispatch_order_not_completion_order(tmp_path):
    from quant_terminal.discovery.adaptive.runner import _difference
    log = rt.create(tmp_path,FAKE,HW,QUICK)
    for key in ("i0-10","i0-2","b0-1","b0-0"):
        log.append("finished",key=key,detail={"k":key})
    log.meta["reference"] = {k:"other" for k in log.slots}
    assert _difference(log)["difference"]=="b0-0"
    for key in ("b0-0","b0-1"):
        log.meta["reference"][key]=log.slots[key]["sha"]
    assert _difference(log)["difference"]=="i0-2"


def test_initialization_failure_never_exposes_a_corrupt_campaign(tmp_path,monkeypatch):
    app = rt.Night(tmp_path/"profile")
    original = Journal.append
    def cut(log,kind,**fields):
        assert kind=="created"
        raise OSError("corte antes de confirmar")
    monkeypatch.setattr(Journal,"append",cut)
    with pytest.raises(OSError,match="corte"):
        rt.create(app.root,FAKE,HW,QUICK)
    assert app.history()==[]
    partial = list(app.root.iterdir())
    assert partial and all(p.suffix!=".sqlite3" for p in partial)
    monkeypatch.setattr(Journal,"append",original)
    new = rt.create(app.root,FAKE,HW,QUICK)
    assert [r["id"] for r in app.history()]==[new.id] and all(p.exists() for p in partial)
    assert Journal.load(app.root,new.id,verify=True).head==new.head


def test_cancel_is_definitive_if_coordinator_dies_before_sealing(tmp_path,monkeypatch):
    app = rt.Night(tmp_path/"profile")
    monkeypatch.setattr(rt,"launch",lambda *a:None)
    sid = app.request("start",dict(config=FAKE,budget=QUICK))["id"]
    assert app.request("cancel",dict(id=sid))["state"]=="stopping"
    monkeypatch.setattr(rt,"_age",lambda e:61)
    assert app.history()[0]["state"]=="cancelled"
    for action in ("resume","repeat","report","export"):
        with pytest.raises(ValueError):
            app.request(action,dict(id=sid))
    assert len([e for e in Journal.load(app.root,sid).events if e["kind"]=="queued"])==1


def test_cancel_with_worker_cut_counts_the_lost_attempt(tmp_path):
    app = rt.Night(tmp_path/"profile")
    log = rt.create(app.root,FAKE,HW,QUICK)
    log.append("queued",token=log.id,limits=log.meta["budget"],usage=usage_of(log))
    log.append("running",pid=1,birth=-1,usage=usage_of(log))
    campaign.dispatch(log,next(campaign.plan(log))[0],usage_of(log),log.id)
    rt.command(log,log.id,"cancel")
    status = app.request("status",dict(id=log.id))
    assert status["state"]=="cancelled"
    assert status["abandoned"]==status["attempts"]==1 and status["pending"]==0
    assert "decision" not in status


@pytest.mark.parametrize("action,expected",[("pause","paused"),("cancel","cancelled")])
def test_accepted_last_command_precedes_final_seal(tmp_path,monkeypatch,action,expected):
    from quant_terminal.discovery.adaptive.runner import Runner

    log = rt.create(tmp_path,FAKE,HW,QUICK)
    log.append("queued",token=log.id,limits=log.meta["budget"],usage=usage_of(log))
    runner = Runner(log,monotonic())
    monkeypatch.setattr(runner,"_monitor",lambda:runner.stop.wait())
    def last_command():
        rt.command(log,log.id,action)
        return "completed"
    monkeypatch.setattr(runner,"_work",last_command)
    assert runner.run()==0
    last = Journal.load(tmp_path,log.id,verify=True).events[-1]
    assert last["kind"]==expected and "fingerprint" not in last


def test_command_from_stale_window_cannot_acknowledge_after_seal_or_new_owner(tmp_path):
    log = rt.create(tmp_path,FAKE,HW,QUICK)
    log.append("queued",token=log.id,limits=log.meta["budget"],usage=usage_of(log))
    old = Journal.load(tmp_path,log.id)
    log.append("paused",usage=usage_of(log))
    with pytest.raises(ValueError):
        rt.command(old,log.id,"cancel")
    log.append("queued",token="b"*32,limits=log.meta["budget"],usage=usage_of(log))
    with pytest.raises(ValueError):
        rt.command(old,log.id,"cancel")
    assert rt.command(log,log.id) is None and rt.command(log,"b"*32) is None


def test_resume_preserves_extension_and_accumulated_cost(tmp_path,monkeypatch):
    app = rt.Night(tmp_path/"profile")
    monkeypatch.setattr(rt,"hardware",lambda _:HW)
    monkeypatch.setattr(rt,"launch",lambda *a:None)
    log = rt.create(app.root,FAKE,HW,dict(profile="balanced",preset="balanced"))
    log.append("paused",usage=dict(seconds=7190,cpu=12000,peak=1500,ram=0))
    extension = dict(profile="intensive",preset="night")
    app.request("resume",dict(id=log.id,budget=extension))
    log = Journal.load(app.root,log.id)
    log.append("paused",usage=dict(seconds=7203,cpu=12037,peak=2500,ram=0))
    current = app.request("resume",dict(id=log.id))
    assert current["budget"]["preset"]=="night" and current["budget"]["profile"]=="intensive"
    assert current["usage"]["seconds"]==7203 and current["usage"]["cpu"]==12037


def test_cancel_and_close_are_serialized_across_connections(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    writer = rt.create(tmp_path,FAKE,HW,QUICK)
    writer.append("queued",token=writer.id,limits=writer.meta["budget"],usage=usage_of(writer))
    reader = Journal.load(tmp_path,writer.id)
    barrier = Barrier(2,timeout=10)
    def stop():
        barrier.wait()
        try:
            return rt.command(reader,reader.id,"cancel")
        except ValueError:
            return "rejected"
    with ThreadPoolExecutor(1) as pool:
        request = pool.submit(stop)
        barrier.wait()
        terminal = rt.transition(writer,"completed",usage=usage_of(writer),fingerprint="test")
        assert (request.result(),terminal) in {("stopping","cancelled"),("rejected","completed")}
    assert Journal.load(tmp_path,reader.id).events[-1]["kind"]==terminal
