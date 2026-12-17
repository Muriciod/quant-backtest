"""Recuento público de ASD-02 sin acceso a originales privados."""
import json
from pathlib import Path

import pytest

from quant_terminal.discovery.config import digest
from quant_terminal.discovery.futures.contract import HISTORY, PROTOCOL, RECIPE_SHA
from quant_terminal.discovery.futures.search import decision


def test_aggregate_preserves_all_cuts_and_compares_verified_trials():
    r = Path(__file__).resolve().parents[1]/"results"/"discovery-0.28.0"
    summary = json.loads((r/"summary.json").read_bytes())
    assert summary["protocol"] == PROTOCOL and summary["recipe"] == RECIPE_SHA
    assert summary["manifest"] == HISTORY["sha256"] and summary["phase"] == "A/B"
    assert len(summary["fingerprints"]) == 51
    assert digest(summary["fingerprints"]) == summary["result_hash"]
    assert len(summary["runs"]) == 2 and summary["identical"] == 51
    for study in summary["runs"]:
        assert study["result_hash"] == summary["result_hash"] and study["verified"]
        assert study["usage"]["cpu"] < 6600 and study["bytes"] < 768*2**20
    assert len(summary["windows"]) == 3
    rows = []
    for i,w in enumerate(summary["windows"]):
        m = w["metrics"]
        assert m["net"] == pytest.approx(m["gross"]-m["costs"]+m["funding"]/1e4)
        assert m["excess"] == pytest.approx(m["net"]-w["controls"]["reference"]["base"]["net"])
        assert len(w["curve"]) == len(w["reference_curve"]) >= 61
        assert w["curve"][0][1] == 10000
        assert w["curve"][-1][1] == pytest.approx((1+m["net"])*10000)
        assert len(w["interiors"]) == 16
        assert len({x["rule"]["number"] for x in w["interiors"]}) == 16
        rows.append(dict(fold=i,stage="external",rule=w["rule"],metrics=m))
    assert decision(rows) == summary["decision"]
    assert "Users" not in json.dumps(summary) and "sqlite3" not in json.dumps(summary)


def test_pilot_examples_are_first_matches_and_cash_is_explicit():
    from quant_terminal.discovery.futures import publication
    report = publication.load()
    assert report["decision"]["outcome"] == "cash"
    assert report["reasons"]["score"] == 48 and report["reasons"]["risk"] == 40
    assert all(w["metrics"]["net"] == 0 and w["funded"]["days"] == 0 for w in report["windows"])
    samples = report["examples"]
    assert samples["cash"]["key"] == "e0" and samples["cash"]["index"] == 0
    assert samples["cash"]["forecast_bp"] is None and samples["cash"]["veto"] == "efectivo"
    assert samples["win"]["key"].startswith("i") and samples["loss"]["key"].startswith("i")
    assert float(samples["win"]["trade"]["net"]) > 0 > float(samples["loss"]["trade"]["net"])
    assert all("id" not in sample and "inputs" not in sample for sample in samples.values())


def test_saved_report_is_offline_and_decisions_remain_hidden_until_reveal(tmp_path,monkeypatch):
    from quant_terminal.discovery.futures import sources, publication
    from quant_terminal.discovery.runtime import DiscoveryRuntime
    monkeypatch.setattr(sources,"data_root",lambda:tmp_path/"absent")
    service = DiscoveryRuntime(tmp_path/"sessions")
    view = service.request("study",{},None)
    assert set(view["examples"]) == {"win","loss","cash"} and "trade" not in view["examples"]["win"]
    assert not service.root.exists() and service.current is None
    info = service.request("example",{"name":"loss"},None)
    assert info["chart"][-1][0] == info["signal"] and "trade" not in info and "outcome" not in info
    sample = service.request("example",{"name":"loss","reveal":True},None)
    assert float(sample["trade"]["net"]) < 0 and len(sample["chart"]) > 24
    for p in ({"name":"order"},{"name":"cash","reveal":"true"},{"name":"win","extra":0}):
        with pytest.raises(ValueError):
            service.request("example",p,None)
    path = tmp_path/"summary.json"
    path.write_bytes(b"{}")
    monkeypatch.setattr(publication,"FILE",path)
    with pytest.raises(ValueError):
        service.request("study",{},None)
