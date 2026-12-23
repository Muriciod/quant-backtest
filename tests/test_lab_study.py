from itertools import islice
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from quant_terminal.discovery.lab import study, plan, templates
from quant_terminal.discovery.config import digest


@pytest.fixture
def root():
    with TemporaryDirectory() as d:
        yield Path(d)


def config(**settings):
    return dict(assets=["BTC"], steps=[60], styles=["day"], seconds=600, trials=4, ram=1024, storage=64) | settings


@pytest.mark.parametrize("options", [dict(trials=120001), dict(cpu=86401), dict(workers=5), dict(seconds=28801),
                                     dict(steps=[5]), dict(assets=["BTCUSDT"]), dict(calls=26), dict(consent=1),
                                     dict(source="outer"), dict(model="--danger"), dict(rules=[{}])])
def test_reject_unregistered_settings(options):
    with pytest.raises(ValueError):
        plan.configure(config(**options))


def test_budget_profiles_strict_and_assisted():
    for name, limit in study.codex.PROFILES.items():
        opts = config(mode="codex", preset=name, calls=25)
        assert plan.configure(opts)["calls"] == 0
        assert plan.configure(opts | dict(consent=True))["calls"] == limit


def test_agenda_mixes_pairs_controls_without_ranking():
    items = list(islice(plan.agenda(plan.configure(config())), 500))
    assert any(j["rule"]["long"]["trigger"]["op"] == "sequence" for j in items)
    assert any(j["why"] == "Cobertura de pares sin poda" for j in items)
    assert any(j["control"] == "doble slippage" for j in items)
    assert any(j["model"] == "hist" for j in items)
    assert all(j["rule"]["assets"] == ["BTC"] for j in items)


def test_pause_resume_consumption_freeze_and_final_integrity(root):
    log = study.create(root, config())
    actions = []
    def command():
        return "paused" if actions and actions[-1] == "finished" else ""
    runner = study.Study(log, command, lambda s: actions.append(s.log.events[-1]["kind"]))
    runner.run()
    assert runner.phase == "paused", log.events[-1]
    assert runner.attempts == 1
    log = study.load(root, log.id, verify=True)
    second = study.Study(log, lambda: "", lambda s: None)
    second.run()
    assert second.phase == "completed", log.events[-1]
    assert second.attempts == 4
    assert [r["ordinal"] for r in second.rows] == [1, 2, 3, 4]
    assert "selection" in log.slots and not log.slots["selection"]["selected"]
    assert study.load(root, log.id, True).result_hash == log.result_hash
    assert not second.pool


def test_mock_quota_fallback_dedup_and_no_outer_feedback(root):
    mock = []
    def provider(*args):
        mock.append(args)
        raise ValueError("Cuota agotada.")
    log = study.create(root, config(mode="codex", preset="economy", consent=True))
    study1 = study.Study(log, lambda: "", lambda s: None, provider)
    study1.consult()
    study1.consult()
    assert len(mock) == 1 and study1.local
    replay = study.Study(study.load(root, log.id), lambda: "", lambda s: None, provider)
    assert replay.calls == 1 and replay.local
    item = next(plan.agenda(replay.c))
    replay.propose([item, item])
    assert len(replay.jobs) == 1 and replay.proposals == 2
    replay.event("freezing", key="selection", selected=[], seal=digest([replay.c, []]))
    replay.local = False
    replay.consult()
    assert len(mock) == 1


def test_charges_survive_interruption(root):
    log = study.create(root, config())
    before = study.Study(log, lambda: "", lambda s: None)
    before.propose([next(plan.agenda(before.c))], 1)
    before.event("charge", ordinal=1, stage="inner", size=1)
    after = study.Study(study.load(root, log.id), lambda: "", lambda s: None)
    assert after.attempts == 1 and after.base["seconds"] >= 3


def test_one_human_rule_has_no_unrequested_variant_as_candidate():
    spec = templates.make("flow_activity", "day", 60) | dict(origin="human", assets=["BTC"])
    tasks = list(plan.agenda(plan.configure(config(specific=True, rules=[spec]))))
    assert tasks[0]["rule"] == spec and all(j["control"] for j in tasks[1:])


def test_limits_leave_room_for_selection_and_both_packages(root, monkeypatch):
    log = study.create(root, config())
    runner = study.Study(log, lambda: "", lambda s: None)
    assert not runner.search_stop()
    runner.usage["cpu"] = runner.c["cpu"]*.95
    assert "CPU" in runner.search_stop()
    runner.usage["cpu"] = 0
    runner.usage["seconds"] = runner.c["seconds"]*.95
    assert "tiempo" in runner.search_stop()
    runner.usage["seconds"] = 0
    # Solo el diario de esta prueba usa una cuota reducida.
    monkeypatch.setattr(type(log), "quota", property(lambda self: 2*2**20))
    log.append("padding", note="0"*855000)
    assert log.quota*.4 < log.path.stat().st_size < log.quota*.45
    assert "disco" in runner.search_stop()
    monkeypatch.setattr(runner, "start_pool", lambda: None)
    runner.run()
    assert "selection" in log.slots and not runner.attempts
    assert "disco" in log.slots["selection"]["message"]
    assert runner.phase == "completed"
    from quant_terminal.discovery.lab import report
    for full in (False, True):
        assert report.verify(report.export(log, full))["full"] is full


def test_similarity_uses_asset_side_and_entry_day_only():
    from quant_terminal.discovery.lab import report
    from quant_terminal.discovery.lab.data import DAY
    trade = dict(asset="BTC", side="long", entry=2*DAY+100)
    a = study.active_days([trade, trade | {"entry":3*DAY}], DAY)
    b = study.active_days([trade, trade | {"entry":4*DAY}], DAY)
    assert report.overlap(a, b) == pytest.approx(1/3)
    for delta in (dict(asset="ETH"), dict(side="short"), dict(entry=4*DAY)):
        assert report.overlap(a, study.active_days([trade | delta], DAY)) == 0
    assert report.overlap("0","0") is None


def test_default_schedule_reaches_specialists_before_repeating_other_windows():
    c = plan.configure({})
    agenda = list(plan.agenda(c))
    assert len(agenda) == 10701
    # Misma colección de propuestas que el primer orden registrado. Solo cambia la secuencia.
    assert digest(sorted(map(plan.key, agenda))) == "ed60756608bccaf7d4da4ea42b453d6f0dfe35a075e97aa95507cd1675e20ff2"
    initial = agenda[:3000]
    assert any(j["model"] == "hist" for j in initial)
    assert any(j["profile"]["leverage"] == 10 for j in initial)
    assert any(all(plan.specialization(j["rule"], c)) for j in initial)


def test_two_workers_refill_without_reordering_results_or_overcharging(root,monkeypatch):
    log=study.create(root,config(workers=2,trials=7))
    runner=study.Study(log,lambda:"",lambda _:None)
    jobs=study.research.Memory(runner.c).batch()[0]
    runner.propose(jobs)
    calls=[]
    class Pipe:
        number=None
        def send(self, request):
            assert self.number is None
            phase,job=request
            last=log.events[-1]
            assert last["kind"]=="charge" and phase==last["stage"]
            self.number=last["ordinal"]
            assert runner.jobs[self.number]==job
            calls.append(self.number)
        def recv(self):
            calls.append(-self.number)
            self.number=None
            return {},{}
    runner.pool=[(None,Pipe(),None) for _ in range(2)]
    monkeypatch.setattr(runner,"tick",lambda force:None)
    monkeypatch.setattr(runner,"receive",lambda p:p.recv())
    monkeypatch.setattr(study,"compact",lambda i,*a:dict(ordinal=i,phase="inner",control="test"))
    runner.batch("inner",list(range(1,8)))
    assert calls[:4]==[1,2,-1,3]
    assert [n for n in calls if n<0]==list(range(-1,-8,-1))
    saved=study.load(root,log.id,True)
    assert [e["ordinal"] for e in saved.events if e["kind"]=="charge"]==list(range(1,8))
    assert list(saved.slots)==["i"+str(n) for n in range(1,8)]
    assert runner.attempts==7 and not runner.in_outer


def test_quantitative_workers_inherit_normal_priority_with_one_thread(monkeypatch):
    seen=[]
    class Pipe:
        def send(self,x): pass
        def recv(self): raise EOFError
        def close(self): pass
    monkeypatch.setattr(study,"initialize",lambda threads,saving=False:seen.append((threads,saving)))
    monkeypatch.setattr(study,"_watch",lambda p:None)
    study._worker(Pipe(),"synthetic")
    assert seen==[(1,False)]
