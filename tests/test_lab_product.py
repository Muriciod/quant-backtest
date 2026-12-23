import json

import pytest

from quant_backtest import __version__
from quant_terminal import build
from quant_terminal.desktop import page
from quant_terminal.discovery.lab import study
from quant_terminal.discovery.journal import ids
from quant_terminal.service import Terminal


def test_lab_package_requires_pinned_files_and_version(tmp_path):
    assert study.VERSION == build.VERSION == __version__ == "0.34.0"
    resources = build.lab_resources()
    assert len(resources)>=9
    with pytest.raises(ValueError,match="ASD-06"):
        build.check_lab(tmp_path)
    for relative in resources:
        target=tmp_path/"_internal"/relative
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes((build.ROOT/relative).read_bytes())
    build.check_lab(tmp_path)
    for relative in resources:
        target=tmp_path/"_internal"/relative
        target.write_bytes(b"{}")
        with pytest.raises(ValueError,match="ASD-06"):
            build.check_lab(tmp_path)
        target.write_bytes((build.ROOT/relative).read_bytes())


def test_researcher_boot_only_opens_configuration(monkeypatch,tmp_path):
    monkeypatch.setattr("sys.argv",["QuantTerminal.exe","--research"])
    t = Terminal(build.ROOT,tmp_path/"preferences.json")
    try:
        assert t.call("boot",{})["data"]["researcher"]
        assert not t.call("lab_start",dict(config=dict(source="historical")))["ok"]
        assert t.call("lab_options",{})["ok"]
        assert not t.lab.active and not ids(t.lab.root)
        assert not t.call("lab_options",{"text":"x"*800001})["ok"]
        assert not t.call("lab_start",dict(config=dict(year=2025)))["ok"]
        assert not t.call("lab_connection",dict(consent=False))["ok"]
        assert not ids(t.lab.root)
    finally:
        t.close()


def test_desktop_has_isolated_launch_and_reader():
    text = page(build.ROOT)
    for term in ("INICIAR INVESTIGACIÓN ADAPTATIVA","Confirmar e iniciar ASD-07","lab_","rlDetail",
                 "rlConfirm","rlReport","rlReplay","rlPending","rlTradeChart","CAL-034","Economic Edge Analyzer","Human Strategy Lab","guia-asd-07.md","Reproducir interior"):
        assert term in text
    assert len(text.encode()) < 2000000
    assert "connect-src 'none'" in text
    assert "rlApi('start'" not in text[text.index("async function startApp()"):]
    assert len(json.loads((build.ROOT/"results/discovery-0.33.0/coverage.json").read_bytes())["files"]) == 60


def test_measured_defaults_and_equal_decisions_on_six_runs():
    from quant_terminal.discovery.lab import runtime

    data=json.loads((build.ROOT/"results/discovery-0.34.0/benchmark.json").read_bytes())
    runs=data["runs"]
    assert [x["workers"] for x in runs]==[1,2,4,4,2,1]
    assert all(x["trials"]==520 and x["counts"]["simulations"]==1040 for x in runs)
    for key in ("economic","decisions","counts","proposals"):
        assert all(x[key]==runs[0][key] for x in runs)
    for n,rate in runtime.RATES.items():
        rows=[x for x in runs if x["workers"]==n]
        actual=60*sum(x["trials"] for x in rows)/sum(x["wall"] for x in rows)
        assert round(actual,3)==rate
    assert runtime.recommended(data["hardware"])["workers"]==data["best"]
    assert len({x["sha"] for x in data["writes"]})==1
    assert data["agenda"]["generations"]["2"]>0
    assert data["compression"]["raw"]>max(x["bytes"] for x in data["compression"]["levels"])
