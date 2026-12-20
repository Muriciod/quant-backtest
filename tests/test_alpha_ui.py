"""El informe V2 comprueba el prefijo y permite recorrer solo decisiones guardadas."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from quant_terminal import desktop
from quant_terminal.service import Terminal

ROOT = Path(__file__).resolve().parents[1]


def test_alpha_direct_open_does_not_start_or_consume_history(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    app = Terminal(ROOT, tmp_path / "QuantTerminal" / "preferences.json")
    try:
        monkeypatch.setattr("sys.argv", ["QuantTerminal.exe", "--alpha"])
        assert app.call("boot", {})["data"]["alpha"]
        assert app.call("alpha_history", {})["data"]["items"] == []
        assert not app.call("alpha_folder", {"id": "../"})["ok"]
        assert not app.call("alpha_start", {"config": {"source": "asd04"}, "budget": {"preset": "night"}})["ok"]
        assert app.call("alpha_history", {})["data"]["items"] == []
        assert app.call("alpha_status", {})["data"]["state"] == "idle"
        assert not app.agent.active and not app.discovery.active
        page = desktop.page(ROOT)
        assert all(x in page for x in ("Alpha Discovery V2", "Iniciar Deep Research", "alphaHistory",
                                        "120.000", "alphaExport", "alphaSetup", "alpha_report"))
        assert "connect-src 'none'" in page
    finally:
        app.close()


def test_alpha_exit_validates_id_and_never_controls_asd03():
    called = []
    def request(action, p):
        called.append((action, p))
        return {"id": "1"*32}
    app = SimpleNamespace(alpha=SimpleNamespace(request=request))
    with pytest.raises(ValueError):
        desktop.night_exit(app, dict(mode="pause", id="2"*32), "alpha")
    assert called == [("status", {})]
    for mode in ("continue", "pause", "cancel"):
        assert desktop.night_exit(app, dict(mode=mode, id="1"*32), "alpha") == "1"*32
        assert called[-1][0] == ("status" if mode=="continue" else mode)


def test_report_refuses_unfinished_or_unknown_window():
    from quant_terminal.discovery.alpha import report
    log = SimpleNamespace(events=[{"kind": "paused"}], id="a"*32)
    with pytest.raises(ValueError):
        report.request(log, "report", {"id": log.id})
    log.events[0]["kind"] = "completed"
    for key in ("i0-1", "../", "e4", "f3", "e00", "report", None):
        with pytest.raises(ValueError):
            report.request(log, "window", {"id": log.id, "key": key})


def test_portable_calibration_report_is_offline_and_escaped():
    from quant_terminal.discovery.alpha import report
    files = {}
    data = dict(config={"source": "calibration", "seed": 10}, version="0.30.0", usage=dict(seconds=1, cpu=2),
                calibration={"common": dict(n=2, candidates=0, favorable=1, cash=3, interval=[0, .84],
                                            upper95=.78, mcse=.2)}, explanation="<script>texto</script>",
                recipe="a"*64, protocol="b"*40, result_hash="c"*64)
    report.write_report(SimpleNamespace(writestr=files.__setitem__), data)
    assert set(files)=={"informe.md","informe.html"}
    assert "0/2" in files["informe.md"]
    html = files["informe.html"]
    assert "<script" not in html and "default-src 'none'" in html and "http" not in html.replace("http-equiv","")


def test_summary_counts_vetoes_and_redundancy_only_over_matching_windows():
    from quant_terminal.discovery.alpha.report import statistics
    rows = []
    for i,fold in enumerate((0,0,1,1)):
        pruned = i==3
        r = dict(rule=dict(number=i+1,family="basis",step=1,model="rule",context="any"),
                 fold=fold,metrics=dict(net=.02,adverse=.01,count=8,positive_both=1 if pruned else 3),
                 reasons=[[0,"data","days"],[0,"data","count"]] if pruned else [],
                 score=None if pruned else 10,eligible=not pruned,pruned=pruned,components={},
                 periods=1 if pruned else 3,signature="same",similarity="coarse",forecast_sha="forecast",
                 predictions=42,simulations=2 if pruned else 6,fits=0)
        rows.append((str(i),r))
    stats = statistics(rows,[1,3,None])
    assert stats["totals"]["inside"]==4 and stats["totals"]["selected"]==2
    assert stats["first"]=={"days":1,"outscored":1} and stats["reasons"]["count"]==1
    assert stats["distinct"]==dict(signature=3,similarity=3,forecast_sha=3)
    assert sum(n for _,_,n in stats["histograms"]["score"])==3
    rows[-1][1]["score"] = 1
    with pytest.raises(ValueError,match="poda"):
        statistics(rows,[1,3,None])


def test_40k_page_loads_only_visible_records_and_sorts_ties_by_ordinal():
    from quant_terminal.discovery.alpha.report import _page
    seen = []
    def detail(key):
        seen.append(key)
        return {"selected":[None]*3} if key=="report" else {}
    slots = {f"i0-{i}":dict(rank=dict(number=i,score=1,net=0,eligible=True,pruned=False))
             for i in reversed(range(1,40001))}
    log = SimpleNamespace(slots=slots,detail=detail)
    result = _page(log,0,39980,{},"score")
    assert result["total"]==40000 and len(seen)==21
    assert result["items"][0]["key"]=="i0-39981" and result["items"][-1]["key"]=="i0-40000"
    assert _page(log,0,0,{"number":"122"},"ordinal")["items"]==[{"key":"i0-122"}]
    with pytest.raises(ValueError):
        _page(log,0,0,{"year":"2025"},"ordinal")
