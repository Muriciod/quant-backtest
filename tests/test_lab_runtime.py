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


def test_new_summary_explains_economics_and_ships_immutable_protocol(lab):
    log = sealed(lab)
    summary = report.totals(log)
    assert summary["study"]=="ASD-07" and summary["simulations"]==4
    assert summary["gross"]+summary["non_positive_gross"]==summary["tested"]
    assert summary["fits"]["fits_failed"]==0
    path = report.export(log)
    assert path.name.startswith("ASD-07-")
    with ZipFile(path) as archive:
        assert b"ASD-07" in archive.read("protocolo.md")
        assert json.loads(archive.read("datos.json"))["source"]=="synthetic"
        assert json.loads(archive.read("hipotesis.jsonl").splitlines()[0])["origin"]=="human"
        assert "Mecanismos" in archive.read("informe.md").decode()
        row = json.loads(archive.read("resultados.jsonl").splitlines()[0])
        assert "edge" in row and "payoff" in row["edge"] and "r" in row
        assert b"personalcode" not in b"".join(archive.read(k) for k in archive.namelist())


def test_candles_are_limited_to_the_paid_contract_and_duration(lab, monkeypatch):
    log = sealed(lab)
    ref = dict(id=log.id, phase="inner",ordinal=1, trade=0)
    first = log.detail("i1")["trades"][0]
    def forbidden(*args):
        pytest.fail("No se deben abrir mercados históricos para un gráfico ficticio.")
    monkeypatch.setattr(study.data,"historical",forbidden)
    out = lab.request("candles",ref)
    assert out["asset"]==first["asset"] and 1 <= len(out["candles"]) <= 240
    assert first["entry"] in [b[0] for b in out["candles"]]
    for p in ({"phase":"outer"},{"trade":-1},{"trade":True},{"trade":10**9},{"ordinal":9999},{"year":2025}):
        with pytest.raises(ValueError):
            lab.request("candles",ref|p)


def test_manual_package_contains_only_validated_interiors(lab):
    log = sealed(lab)
    text = lab.request("packet",dict(id=log.id))
    assert "ASD-07" in text and "Texto privado" not in text and "personalcode" not in text
    assert json.loads(text)["summary"]["trials"]==2


def test_reserve_requires_exe_and_separate_action_and_no_previous_diary(lab, monkeypatch):
    import sys
    config = dict(source="calibration",stage="evaluation",trials=361440,seconds=86400,storage=4096,
                  cpu=86400,duration="intensive")
    with pytest.raises(ValueError,match="EXE"):
        lab.request("start",dict(config=config, confirm="CAL-034", intensive=True))
    monkeypatch.setattr(sys,"frozen",True,raising=False)
    with pytest.raises(ValueError,match="Confirmá"):
        lab.request("start",dict(config=config))
    with pytest.raises(ValueError,match="intensivo"):
        lab.request("start",dict(config=config, confirm="CAL-034"))
    assert not lab.active and not lab.request("history",{})
    # Una cabecera ficticia representa una interrupción previa, sin generar paneles reservados.
    filled = plan.configure(config)
    old = study.Journal.create(lab.root,dict(config=filled,version=study.VERSION,revision=study.REVISION,
        protocol=study.protocol(filled),signature=digest(filled),budget=dict(storage=4096)))
    old.append("paused")
    with pytest.raises(ValueError,match="registrada"):
        lab.request("start",dict(config=config,confirm="CAL-034",intensive=True))
    assert not lab.active and len(lab.request("history",{}))==1


def test_review_exposes_separate_pilots_by_version(lab):
    new = lab.request("published",dict(version="0.34.0"))
    assert len(new["runs"])==18 and new["charged"]==3240 and not new["aggregate"]["ready"]
    assert len(lab.request("published",dict(version="0.33.0"))["rows"])==18
    with pytest.raises(ValueError):
        lab.request("published",dict(version="other"))


def test_resources_and_preferred_settings_keep_reserves():
    hw=dict(ram=32000,physical=8,logical=16,available=4600,free=13000)
    c=runtime.recommended(hw)
    assert c["source"]=="historical" and c["duration"]=="deep" and c["seconds"]==28800
    assert c["storage"]+10240<=hw["free"] and c["ram"]+1024<=hw["available"]
    assert c["workers"]<=4 and c["trials"]==120000 and c["mode"]=="local"
    assert c==plan.configure(c)


def test_compact_explains_both_sides_training_support_and_dual_origins(lab):
    log = study.create(lab.root,spec())
    runner = study.Study(log, lambda:"", lambda _:None)
    job = plan.basic(runner.c,runner.c["rules"][0]) | dict(model="ridge")
    runner.propose([job | dict(control="sin régimen"), job])
    runner.event("charge", size=1, ordinal=1, stage="inner")
    result = engine.Simulator("synthetic").run(job)
    runner.event("finished", row=study.compact(1,"inner",runner.jobs[1],result), key="i1", detail=result)
    runner.event("completed", fingerprint=log.result_hash)
    with ZipFile(report.export(log)) as z:
        info = json.loads(z.read("resumen.json"))
        assert info["tested"] == info["dual_role"] == 1
        assert json.loads(z.read("hipotesis.jsonl"))["ordinal"]==1
        row = json.loads(z.read("resultados.jsonl"))
        assert len(row["training_plan"])==3
        for part, original in zip(row["training_plan"], result["training"], strict=True):
            for k in ("asset","cutoff","samples","minimum","purge","class_counts","eligible"):
                assert part[k] == original[k]
        assert set(x["label"] for x in info["axes"]["side"])=={"long","short"}
        activity, = info["activity"]
        assert activity["label"]=="day" and activity["closures"]==result["base"]["count"]
        assert activity["blocks"]==result["base"]["blocks"]
        assert "Texto privado" not in z.read("informe.md").decode()


@pytest.mark.parametrize("available,physical,workers", [(7800,8,4),(6200,8,2),(9500,4,2),(4200,8,1)])
def test_only_profiled_workers_fit_memory_and_spare_physical_cores(monkeypatch,available,physical,workers):
    hw = dict(ram=32768,available=available,logical=physical*2,physical=physical,free=15000)
    monkeypatch.setattr(runtime,"RATES",{1:110.,2:170.,4:200.},raising=False)
    c=runtime.recommended(hw)
    assert c["workers"]==workers and c["ram"]+1024<=available
    assert c["storage"]+10240<=hw["free"] and c["cpu"]==c["seconds"]*(workers+1)
    monkeypatch.setattr(runtime,"RATES",{1:110.,2:114.,4:115.})
    assert runtime.recommended(hw)["workers"]==1
