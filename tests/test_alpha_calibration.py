"""Contrapruebas del laboratorio reducido. Solo calendarios inventados."""
import json
import math
from dataclasses import replace
from pathlib import Path

import pytest

from quant_terminal.discovery.adaptive.contract import windows
from quant_terminal.discovery.adaptive.panel import assemble, origins
from quant_terminal.discovery.alpha import calibration as lab


def test_registered_seeds_and_clock():
    assert len(lab.SCENARIOS) == 9
    settings = [lab.experiment(i) for i in range(18)]
    assert len({(x["scenario"], x["seed"]) for x in settings}) == 18
    assert not set(x["seed"] for x in settings).intersection(lab.RECIPE["diagnostic_seeds"])
    for i in (-1, 18, True, 0.0):
        with pytest.raises(ValueError):
            lab.experiment(i)
    for change in ({"design": "history"}, {"source": "asd03"}, {"scenario": "unknown"}, {"seed": True}):
        with pytest.raises(ValueError):
            next(lab.synthetic(settings[0] | change))


def test_clopper_pearson_and_denominator():
    row = dict(scenario="common", candidate=False, favorable=1, cash=1)
    r = lab.aggregate([row, row])["common"]
    assert r["n"] == r["favorable"] == r["cash"] == 2
    assert r["upper95"] == pytest.approx(1 - math.sqrt(.05))
    assert r["interval"] == pytest.approx([0, 1 - math.sqrt(.025)])
    assert r["mcse"] == pytest.approx(math.sqrt(5/72))
    assert lab.aggregate([]) == {}
    assert lab.aggregate([row | {"candidate": True, "favorable": 3, "cash": 0}])["common"]["interval"] == pytest.approx([.025, 1])
    for change in ({"scenario": "bad"}, {"candidate": "false"}, {"cash": 3}, {"favorable": -1}):
        with pytest.raises(ValueError):
            lab.aggregate([row | change])


@pytest.mark.parametrize("scenario", lab.SCENARIOS)
def test_five_markets_and_oracle(scenario):
    config = lab.experiment(0) | {"scenario": scenario, "seed": 3077000}
    p = assemble(dict(source="fictitious", scenario="iid", seed=config["seed"]), lab.synthetic(config))
    p = replace(p, config=config)
    assert p.opens.shape == (1512, 5)
    assert p.hashes["BTCUSDT"] == next(lab.synthetic(config))[0].sha256
    if scenario in ("positive", "negative", "partial", "break", "friction"):
        bounds = windows("demo", 0)[-1]
        oracle = lab.oracle(p.prefix(bounds[1]), bounds)
        if scenario == "friction":
            assert oracle["base"]["count"] == 0
        else:
            side = "short" if scenario == "negative" else "long"
            assert oracle["base"][side] == oracle["base"]["count"] > 0
            assert oracle["adverse"]["net"] > 0
        if scenario == "break":
            bounds = windows("demo", 1)[-1]
            assert lab.oracle(p.prefix(bounds[1]), bounds)["base"]["count"] == 0
    assert len(origins(*windows("demo", 1)[-1], 1)) == 166


def test_published_diagnostic_is_complete_without_rerunning_the_campaign():
    from quant_terminal.discovery.alpha.search import METHODS_SHA

    path = Path(__file__).resolve().parents[1]/"results"/"discovery-0.30.0"/"calibration.json"
    report = json.loads(path.read_text(encoding="utf8"))
    assert report["status"] == "completed" and report["verdict"] == "reduced"
    assert report["calibration"] == lab.RECIPE_SHA and report["methods"] == METHODS_SHA
    assert [(r["seed"], r["scenario"]) for r in report["runs"]] == [
        (seed,s) for seed in lab.RECIPE["diagnostic_seeds"] for s in lab.SCENARIOS]
    assert len({r["inputs"]["BTCUSDT"] for r in report["runs"]}) == 18
    for r in report["runs"]:
        assert len(r["oracle"]) == len(r["interior"]) == 3
        for cut in r["interior"]:
            assert len(set(cut["proposals"])) == len(cut["proposals"]) == sum(lab.RECIPE["batches"])
        for m in r["modes"].values():
            assert m["cash"] == m["chosen"].count(None)
            assert len(m["net"]) == len(m["adverse"]) == len(m["chosen"]) == 3
            assert m["candidate"] == (not m["cash"] and m["favorable"] == 3 and sum(m["adverse"]) > 0)
    for mode in lab.RECIPE["modes"]:
        assert report["aggregate"][mode] == lab.aggregate([r["modes"][mode] for r in report["runs"]])
