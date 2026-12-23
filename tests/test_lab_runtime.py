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


def test_reproducible_economic_hash_does_not_depend_on_clocks(lab):
    first, second = sealed(lab), sealed(lab)
    one, two = report.totals(first), report.totals(second)
    assert one["economic_sha"] == two["economic_sha"]
    assert one["economic_sha"] == digest({k:v["row"]["economic_sha"] for k,v in first.slots.items()})
    assert one["controls"] == 1 and one["tested"] == 1 and one["dual_role"] == 0
    assert one["exposure"]["compared"] == 0 and one["specialists"] == 0
    with ZipFile(report.export(first)) as z:
        assert json.loads(z.read("resumen.json"))["economic_sha"] == one["economic_sha"]
        assert "Texto privado" not in z.read("informe.md").decode()
        assert "exposicion_efectiva" in z.read("resultados.csv").decode()


def test_same_quantity_report_requires_matching_trades_and_live_profiles():
    row = dict(count=7, identity="base", parent="", profile={"leverage":1}, effective_exposure=.1,
               max_exposure=.2, binding_caps={"riesgo":7}, rate=.04, size_sha="one")
    pair = row | dict(parent="base", identity="size", profile={"leverage":3})
    changed = pair | dict(identity="other", size_sha="two")
    inactive = pair | dict(identity="inactive", count=0, binding_caps={}, effective_exposure=None, max_exposure=None)
    unrelated = row | dict(identity="model", parent="base")
    data = report.exposure([row, pair, changed, inactive, unrelated])
    assert data["same"] == 1 and data["compared"] == 2
    assert data["binding"] == {"riesgo":28} and data["peak"] == .2


def test_zip_rechecks_the_lab_reserve_if_free_space_changes(lab, monkeypatch):
    from types import SimpleNamespace
    log = sealed(lab)
    available = iter((11000, 9999))
    monkeypatch.setattr(report.shutil, "disk_usage",
                        lambda path: SimpleNamespace(free=next(available, 9999)*2**20))
    with pytest.raises(report.Limit, match="reserva"):
        report.export(log)
    assert not list(lab.root.glob("*.part")) and not list(lab.root.glob("*.zip"))


def test_scientific_status_is_distinct_from_profit_and_control(lab):
    log = sealed(lab)
    result = lambda k: lab.request("results", dict(id=log.id, filter="all", status=k))
    assert result("control")["total"] == 1
    assert result("rejected")["total"] == 1
    assert result("candidate")["total"] == result("frozen")["total"] == 0
    with pytest.raises(ValueError):
        result("other")


def test_preview_journal_with_different_schedule_is_kept_read_only(lab):
    from quant_terminal.discovery.journal import Journal
    meta = study.create(lab.root, spec()).meta.copy()
    meta.pop("revision", None)
    preview = Journal.create(lab.root, meta)
    preview.append("paused")
    before = preview.path.read_bytes()
    assert next(item for item in lab.request("history", {}) if item["id"] == preview.id)["state"] == "incompatible"
    with pytest.raises(ValueError, match="revisión"):
        lab.request("resume", dict(id=preview.id))
    assert preview.path.read_bytes() == before


def test_partial_calibration_report_names_limit_and_counts(lab):
    log = study.create(lab.root, spec(source="calibration", trials=135))
    log.append("charge", size=135, stage="calibration", ordinal=0)
    log.append("limited", message="Presupuesto agotado.")
    result = lab.request("report", dict(id=log.id))
    assert "límite alcanzado" in result["markdown"]
    assert "0 de 18" in result["markdown"] and "135 cargos" in result["markdown"]
    with ZipFile(report.export(log)) as archive:
        assert archive.read("informe.md").decode() == result["markdown"]


def test_forced_selection_in_synthetic_fixture_reaches_only_one_outer_report(lab, monkeypatch):
    # Se fuerza únicamente la identidad elegida para recorrer el exterior ficticio.
    # Ni los precios, ni la ejecución, ni la decisión económica se sustituyen.
    freezes = []
    def pick_one(rows):
        assert rows and all(r["phase"] == "inner" for r in rows)
        freezes.append(len(rows))
        return [rows[0]["ordinal"]]

    monkeypatch.setattr(study.analytics, "freeze", pick_one)
    op = lab.request("start", dict(config=spec(source="synthetic", trials=5)))
    lab.thread.join(650)
    state = lab.request("status", {})
    assert state["state"] == "completed" and freezes == [4] and state["outer"] == 1, state
    ref = dict(id=op["id"])
    log = study.load(lab.root, op["id"], True)
    seal = log.slots["selection"]
    assert seal["selected"] == [1] and log.slots["o1"]["seq"] > seal["seq"]
    assert all(e["kind"] not in ("proposed", "consult") for e in log.events[seal["seq"]:])
    assert log.detail("i1")["window"][-1] == log.detail("o1")["window"][0]
    assert lab.request("results", ref | dict(filter="outer"))["total"] == 1
    assert lab.request("results", ref | dict(filter="skipped"))["total"] == 3
    with pytest.raises(ValueError, match="interior"):
        lab.request("replay", ref | dict(phase="outer", ordinal=1))
    with ZipFile(lab.root/state["package"]) as z:
        assert "detalle/o1.json" in z.namelist() and "detalle/i1.json" not in z.namelist()
        assert b"Texto privado" not in b"".join(z.read(name) for name in z.namelist())
        assert json.loads(z.read("resumen.json"))["selected"] == [1]
