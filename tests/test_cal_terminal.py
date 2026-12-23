from pathlib import Path
from types import SimpleNamespace

import pytest

from quant_terminal import desktop
from quant_terminal.service import Terminal


ROOT = Path(__file__).resolve().parents[1]


def test_calibration_controls_never_initiate_market_preflight(tmp_path,monkeypatch):
    from quant_terminal.discovery.alpha import runtime as base
    from quant_terminal.discovery.multi import contract,data
    # La prueba cubre ambos presupuestos sin depender de la RAM libre del escritorio.
    hw = dict(physical=8, logical=16, ram=32000, available=24000, free=42000)
    monkeypatch.setattr(base, "hardware", lambda root: hw)
    for target,key in ((contract,"preflight"),(data,"preflight"),(data,"load")):
        monkeypatch.setattr(target,key,lambda *_:pytest.fail("No acceder a precios."))
    app = Terminal(ROOT,tmp_path/"config.json")
    try:
        options = app.call("cal_options",{})
        assert options["ok"] and set(options["data"]["profiles"])=={"test","night"}
        for preset in ("test","night"):
            check = app.call("cal_check",dict(config={},budget=dict(preset=preset)))
            assert check["ok"] and check["data"]["proof"] is None
            assert check["data"]["budget"]["seconds"]<=28800
        with monkeypatch.context() as low:
            low.setitem(hw,"available",6800)
            blocked = app.call("cal_check",dict(config={},budget=dict(preset="night")))
            assert not blocked["ok"] and "Memoria insuficiente" in blocked["error"]
        for payload in ({"source":"asd05"},{"law":"evaluation"},{"seed":0},{"workers":4}):
            assert not app.call("cal_check",dict(config=payload,budget={"preset":"test"}))["ok"]
        assert not app.call("cal_audit",{"id":"..\\entrada"})["ok"]
        assert app.call("cal_audit",{})["data"]["totals"]["count"]==203
        assert not app.call("cal_archive",{"hash":"z"*64})["ok"]
        assert app.call("cal_history",{})["data"]["total"]==0
        assert app.call("cal_transfer",{})["data"]["state"]=="completed"
        assert app.call("cal_status",{})["data"]=={"state":"idle"}
    finally:
        app.close()


def test_desktop_routes_all_three_calibration_close_options_only_to_cal():
    calls = []
    owner = SimpleNamespace(request=lambda action,p:calls.append((action,p)) or {"id":"abc"})
    app = SimpleNamespace(cal=owner)
    for mode in ("continue","pause","cancel"):
        assert desktop.night_exit(app,{"id":"abc","mode":mode},"cal")=="abc"
    assert [k for k,p in calls]==["status","status","pause","status","cancel"]
    with pytest.raises(ValueError):
        desktop.night_exit(app,{"id":"otro","mode":"cancel"},"cal")


def test_repair_workflow_and_nine_filters_in_local_page():
    page = desktop.page(ROOT)
    for action in ("calStart","calAudit","calHome","calHistory","calTrace","calExport","calStop","calExit"):
        assert "actions."+action in page
    for label in ("Diagnóstico del investigador","Comprobación breve","Calibración nocturna",
                  "Falso positivo","Abstención","Potencia","Oráculo","Auditar","CAL-032"):
        assert label in page
    for field in ("Case","Engine","Direction","Asset","Step","Family","Model","Checks","Stage"):
        assert "Cal"+field in page


def test_mixed_rules_distinguish_primary_asset_from_the_generalist_cross():
    page = desktop.page(ROOT)
    for text in ("cruce EMA en 5 activos","Especialista + cruce generalista","Solo especialista",
                 "Solo generalista","rama generalista de cruce EMA8/21"):
        assert text in page
    assert "especialista adicional de cruce" not in page
    assert "Se eligió una regla por corte entre" not in page


def test_bundle_must_supply_both_protocols_and_verified_resources(tmp_path):
    from quant_terminal import build
    files = build.diagnosis_resources()
    assert {"docs/protocolo-cal-032.md","docs/protocolo-asd-05.md",
            "results/discovery-0.32.0/examples.json","quant_terminal/discovery/diagnosis/reference.json"}<=files.keys()
    with pytest.raises(ValueError,match="CAL-032"):
        build.check_diagnosis(tmp_path)
    for rel in files:
        target = tmp_path/"_internal"/rel
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((build.ROOT/rel).read_bytes())
    build.check_diagnosis(tmp_path)
    target.write_bytes(b"{}")
    with pytest.raises(ValueError,match="CAL-032"):
        build.check_diagnosis(tmp_path)


def test_closing_releases_large_journal_caches_without_opening_a_new_study(tmp_path):
    app = Terminal(ROOT,tmp_path/"preferences.json")
    assert app._cal is None
    for runtime in (app.multi,app.alpha):
        runtime._cached = object()
    app.close()
    app.close()
    assert app._cal is None
    assert app.multi._cached is app.alpha._cached is None
    other = Terminal(ROOT,tmp_path/"preferences.json")
    other.cal._cached = object()
    other.close()
    assert other.cal._cached is None


def test_close_reads_only_the_tail_of_sealed_studies_and_checks_active_work(tmp_path):
    from quant_terminal.discovery.journal import Journal

    called = []
    app = SimpleNamespace(discovery=SimpleNamespace(root=tmp_path),
                          call=lambda method,params:called.append(method) or {"data":{"id":"open"}})
    for study,folder in (("multi","multi"),("cal","diagnosis"),("night","night"),("alpha","alpha")):
        root = tmp_path/folder
        log = Journal.create(root,dict(budget={"storage":12}))
        log.append("completed")
        assert desktop.closing_study(app,study) is None
        assert not called
        log = Journal.create(root,dict(budget={"storage":12}))
        log.append("running")
        assert desktop.closing_study(app,study)=="open"
        assert called.pop()==study+"_status"
        log.append("cancelled")
        assert desktop.closing_study(app,study) is None
        assert not called
