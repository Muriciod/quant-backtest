from contextlib import closing
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import pytest

from quant_terminal.discovery.lab import engine, plan, report, runtime, study, templates
from quant_terminal.discovery.config import canonical, digest
from quant_terminal.discovery.journal import acquire
from quant_terminal.service import Terminal


@pytest.fixture
def lab():
    with TemporaryDirectory() as root:
        service = Terminal(Path.cwd(), Path(root)/"preferences.json")
        yield service.lab
        service.close()


def human():
    return templates.make("flow_activity", "day", 60) | dict(id="personalcode", name="Texto privado", assets=["BTC"])


def spec(**options):
    return dict(rules=[human()], styles=["day"], steps=[60], assets=["BTC"], trials=2, specific=True,
                ram=1024, storage=64, seconds=600) | options


def sealed(lab):
    with closing(acquire(lab.root)):
        log = study.create(lab.root, spec())
        runner = study.Study(log, lambda: "", lambda s: None)
        job = next(plan.agenda(runner.c))
        runner.propose([job, next(plan.controls(job))], advance=2)
        runner.event("backtesting")
        sim = engine.Simulator("synthetic")
        for n, job in runner.jobs.items():
            runner.event("charge", size=1, ordinal=n, stage="inner")
            result = sim.run(job)
            runner.event("finished", row=study.compact(n, "inner", job, result), key="i"+str(n), detail=result)
        runner.event("completed", fingerprint=log.result_hash)
        return log


def test_campaign_request_limits_and_official_publication(lab):
    with pytest.raises(ValueError, match="Confirmá"):
        lab.request("start", {"config":spec(source="historical")})
    with pytest.raises(ValueError):
        lab.request("connection", {})
    assert len(lab.request("published", {})["rows"]) == 18
    options = lab.request("options", {})
    assert len(options["templates"]) == 14 and options["defaults"]["calls"] == 0
    assert canonical(options)


def test_library_versions_private_note_and_validation(lab):
    req = lab.request
    assert req("library", {}) == []
    text = canonical(human())
    assert req("validate", {"text":text}) == human()
    first = req("save", dict(text=text))
    assert first["rule"]["origin"] == "human"
    assert req("save", dict(text=text, id=first["id"]))["rule"]["version"] == 2
    assert req("save", dict(archive=True, id=first["id"]))
    assert len(req("library", {})) == 2 and all(r["archived"] for r in req("library", {}))
    assert req("save", dict(archive=False, id=first["id"]))
    path = lab.root/req("rule", dict(text=text))
    assert json.loads(path.read_text("utf8")) == human()
    data = dict(market="Desconocido", clock="", entry="", exit="", risk="", evidence="Terceros")
    assert req("save_pending", dict(fields=data)) == data == req("pending", {})
    with pytest.raises(ValueError):
        req("save_pending", dict(fields=data | {"run":True}))
    assert req("history", {}) == []


def test_automatic_report_includes_private_replay_and_protects_compact(lab):
    log = sealed(lab)
    req = lab.request
    sid = dict(id=log.id)
    assert req("status", sid)["state"] == "completed" == req("history", {})[0]["state"]
    summary = req("report", sid)
    assert summary["summary"]["tested"] == 1
    assert req("results", sid | dict(filter="skipped"))["total"] == 2
    assert req("results", sid | dict(filter="outer"))["total"] == 0
    assert req("results", sid | dict(filter="controls"))["total"] == 1
    assert req("results", sid | dict(indicator="flow", query="privado"))["total"] >= 1
    row = req("detail", sid | dict(ordinal=1, phase="inner"))
    assert len(row["comparisons"]) == 1 and row["related"][0]["ordinal"] == 2
    assert canonical(row)
    for full in (True, False):
        package = lab.root/req("export", sid | dict(full=full))
        assert report.verify(package)["full"] is full and package == report.export(log, full)
        with ZipFile(package) as z:
            raw = b"".join(z.read(f) for f in z.namelist())
            assert (b"Texto privado" in raw) == full
            assert (b"personalcode" in raw) == full
            assert ("detalle/i1.json" in z.namelist()) == full
            assert b"resultados.csv" in raw and b"contrastes.jsonl" in raw
            assert json.loads(z.read("resumen.json"))["trials"] == 2
    with ZipFile(package, "a") as z:
        z.writestr("extra", b"0")
    with pytest.raises(ValueError):
        report.verify(package)
    with pytest.raises(ValueError):
        report.export(log)


def test_replay_never_selects_even_if_eligible(lab, monkeypatch):
    log = sealed(lab)
    def no_selection(*args):
        pytest.fail("Nunca debe seleccionar una regla durante la reproducción")
    monkeypatch.setattr(study.analytics, "freeze", no_selection)
    args = dict(id=log.id, phase="inner", ordinal=1)
    session = lab.request("replay", args)
    assert session["id"] != log.id and session["replay"]
    lab.thread.join(650)
    state = lab.request("status", {})
    assert state["state"] == "completed", state
    assert not state["active"] and not state["outer"] and state["trials"] == 1
    assert report.verify(lab.root/state["package"])["full"] is False
    with pytest.raises(ValueError):
        lab.request("resume", dict(id=state["id"]))


def test_interrupted_outer_is_never_repeated(lab):
    with closing(acquire(lab.root)):
        log = study.create(lab.root, spec())
        run = study.Study(log, lambda: "", lambda s: None)
        job = next(plan.agenda(run.c))
        run.propose([job])
        run.event("freezing", key="selection", selected=[1], seal=digest([run.c,[job]]))
        run.event("charge", stage="outer", size=1, ordinal=1)
        with pytest.raises(study.Limit, match="incompleto"):
            study.Study(study.load(lab.root, log.id, True), lambda: "", lambda s: None).search()


def test_terminal_keeps_other_payload_limits(lab):
    t = Terminal(Path.cwd(), lab.root/"other"/"preferences.json")
    try:
        assert not t.call("save", {"padding":"x"*5000})["ok"]
        rule = human() | dict(hypothesis="á"*900)
        assert t.call("lab_validate", dict(text=canonical(rule)))["data"] == rule
        assert not t.call("lab_save", dict(text={"code":"pass"}))["ok"]
    finally:
        t.close()
