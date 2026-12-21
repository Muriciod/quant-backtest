"""El puente de escritorio no expone rutas, etiquetas ni escenarios fuera de receta."""
import json
from pathlib import Path

import pytest

from quant_terminal import desktop
from quant_terminal.discovery.adaptive import runtime
from quant_terminal.service import Terminal

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def terminal(tmp_path,monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA",str(tmp_path))
    app = Terminal(ROOT,tmp_path/"QuantTerminal"/"preferences.json")
    yield app
    app.close()


def test_night_bridge_is_lazy_offline_separate_from_legacy_and_agent(terminal,monkeypatch):
    monkeypatch.setattr(runtime,"launch",lambda *a:pytest.fail("No iniciar por abrir"))
    result = terminal.call("night_options",{})
    assert result["ok"] and result["data"]["grammar"]==5600
    assert result["data"]["folder"].startswith("%LOCALAPPDATA%")
    assert "Users" not in json.dumps(result)
    assert terminal.call("night_history",{})==dict(ok=True,data=dict(items=[],total=0))
    assert terminal.call("night_status",{})["data"]==dict(state="idle")
    assert not terminal.discovery.active and not terminal.agent.active
    assert not terminal.night.root.exists()
    assert terminal.night.root.parent==terminal.discovery.root
    assert terminal.night.profile==runtime.default_profile()


@pytest.mark.parametrize("action,p",[
    ("start",dict(config=dict(source="asd03",seed=1),budget=dict(preset="night",profile="balanced"))),
    ("start",dict(config=dict(source="asd03"),budget=dict(preset="test",profile="saving"))),
    ("start",dict(config=dict(source="asd03"),budget=dict(preset="night",profile="saving",seconds=90000))),
    ("start",dict(config=dict(source="asd03"),code="x")),("status",dict(id="../")),
    ("download",dict(source="latest")),("check",dict(path="ASD-02")),
    ("repeat",dict(id="0"*32,config={})),("resume",dict(id="1"*32)),("command",{}),
    ("report",{}),("detail",{}),("export",dict(path=".")),("agent",dict(id="1"*32)),
    ("decision",dict(id="a"*32,reveal=True)),("funded",dict(settings={"target_pct":0}))])
def test_rejects_invalid_requests_before_launch(terminal,monkeypatch,action,p):
    from quant_terminal.discovery.futures import sources
    monkeypatch.setattr(sources,"history",lambda *a:pytest.fail("Origen prohibido"))
    monkeypatch.setattr(runtime,"launch",lambda *a:pytest.fail("Inicio prohibido"))
    assert not terminal.call("night_"+action,p)["ok"]
    assert terminal.call("night_history",{})["data"]["items"]==[]


def test_window_close_allows_only_the_three_explicit_choices(terminal,monkeypatch):
    monkeypatch.setattr(runtime,"launch",lambda *args:None)
    sid = terminal.call("night_start",dict(config={"source":"fictitious"},
                        budget=dict(preset="test",profile="saving")))["data"]["id"]
    assert not terminal.call("discovery_history",{})["data"]["items"]
    for bad in (dict(mode="continue"),dict(id=sid,mode="x"),dict(id="b"*32,mode="cancel")):
        with pytest.raises(ValueError):
            desktop.night_exit(terminal,bad)
    assert desktop.night_exit(terminal,dict(id=sid,mode="continue"))==sid
    assert terminal.call("night_status",{})["data"]["state"]=="queued"
    assert desktop.night_exit(terminal,dict(id=sid,mode="pause"))==sid
    assert terminal.call("night_status",{})["data"]["state"]=="pausing"
    assert desktop.night_exit(terminal,dict(id=sid,mode="cancel"))==sid
    assert terminal.call("night_status",{})["data"]["state"]=="stopping"


def test_offline_desktop_has_night_actions_and_does_not_supply_remote_resources():
    text = desktop.page(ROOT)
    assert "connect-src 'none'" in text
    assert len(text.encode("utf8"))<2*1024*1024
    for s in ("Investigación nocturna","Iniciar investigación","Cerrar ventana y seguir","Pausar y salir",
              "Detener y salir","window.nightCloseDialog","Validación interior","Evaluación exterior",
              "Independiente sin evaluar","Demostración ficticia","Revelar desenlace","Informe de la mañana"):
        assert s in text
    for path in (ROOT/"quant_terminal/ui").glob("7*-night*.js"):
        source = path.read_text(encoding="utf8")
        assert all(key not in source for key in ("fetch(","eval(","localStorage","innerHTML = error.message"))


def test_night_bundle_needs_both_pinned_files_and_version(tmp_path):
    from quant_backtest import __version__
    from quant_terminal import build
    from quant_terminal.discovery.adaptive import contract,inputs
    assert contract.RECIPE["version"]=="0.29.0"
    assert __version__==build.VERSION=="0.32.0"
    assert inputs.approved()["months"]==360 and len(inputs.PREFLIGHT)==40
    for file in (Path(contract.__file__).with_name("recipe.json"),inputs.ELIGIBILITY):
        with pytest.raises(ValueError,match="ASD-03"):
            build.check_adaptive(tmp_path)
        dest = tmp_path/"_internal"/file.relative_to(ROOT)
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(file.read_bytes())
    build.check_adaptive(tmp_path)
    dest.write_bytes(b"{}")
    with pytest.raises(ValueError,match="ASD-03"):
        build.check_adaptive(tmp_path)


def test_published_exe_benchmark_is_synthetic_reconciled_and_repeated():
    from decimal import Decimal as D,localcontext
    from quant_terminal.discovery.adaptive import contract

    raw = (ROOT/"results/discovery-0.29.0/benchmark.json").read_text(encoding="utf8")
    b = json.loads(raw)
    assert b["recipe"]==contract.RECIPE_SHA and b["protocol"]==contract.PROTOCOL
    assert b["config"]==contract.experiment(dict(source="fictitious",design="mirror"))
    assert b["config"]["seed"] not in contract.CALIBRATION["seeds"]
    assert b["evaluated"]==sum(contract.batches(b["config"]))*3==b["counts"]["proposals"]
    assert b["counts"]["inside"]==3*b["evaluated"]-2*b["pruned"]
    assert b["simulations"]==2*(b["counts"]["inside"]+3)+48+6
    assert b["result_hash"]==b["repetition"]["result_hash"]==b["audit"]["result_hash"]
    delivered = b["distribution"]
    assert delivered["result_hash"]==delivered["audit"]["result_hash"]==b["result_hash"]
    assert delivered["audit"]["fingerprints"]==b["fingerprints"]
    assert delivered["audit"]["counts"]==b["audit"]["counts"]
    assert delivered["audit"]["journal_bytes"]==delivered["journal_bytes"]
    assert delivered["journal_bytes"]+delivered["audit"]["zip_bytes"]<4*2**30
    assert delivered["zip_sha256"] in (ROOT/"docs/informe-0.29.0.md").read_text(encoding="utf8")
    assert b["audit"]["fingerprints"]==b["fingerprints"]==753
    assert b["audit"]["counts"]["inner_base"]==b["operations"]
    assert sum(c["fits"] for c in b["cuts"])+3==b["fits"]
    assert b["errors"]==b["abandoned"]==0
    assert sum(b["models"].values())==sum(b["stats"]["families"].values())==720
    assert sum(b["stats"]["first"].values())+b["stats"]["funnel"][-1]==720
    assert b["journal_bytes"]+b["audit"]["zip_bytes"]<4*2**30
    for run in (b,b["repetition"],delivered):
        assert sum(s["active_s"] for s in run["stages"])==pytest.approx(run["usage"]["seconds"],abs=.01)
        assert sum(s["cpu_s"] for s in run["stages"])==pytest.approx(run["usage"]["cpu"],abs=.01)
        assert run["usage"]["cpu"]<86400 and run["usage"]["seconds"]<28800
    with localcontext() as context:
        context.prec = 48
        for cut in b["cuts"]:
            m = cut["external"]
            expenses = sum(D(m[k+"_usdt"]) for k in ("fees","spread","slippage"))
            net = D(m["gross_usdt"])+D(m["funding_usdt"])-expenses
            assert abs(net-D(m["net_usdt"]))<D("1e-16")
            assert abs(net+10000-D(m["capital_end_usdt"]))<D("1e-16")
    assert all(x not in raw.lower() for x in ("c:/","onedrive","users","sqlite","token","birth","pids"))
