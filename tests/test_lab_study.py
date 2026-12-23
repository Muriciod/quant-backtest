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


@pytest.mark.parametrize("options", [dict(trials=120001), dict(cpu=86401), dict(workers=3), dict(seconds=28801),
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
