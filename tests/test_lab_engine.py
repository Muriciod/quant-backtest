import numpy as np
import pytest

from quant_terminal.discovery.config import canonical
from quant_terminal.discovery.lab import analytics, engine, templates


def job(model="rule", side="both", style="day", step=60):
    rule = templates.make("flow_activity", style, step) | dict(assets=["BTC"], direction=side)
    return dict(rule=rule, model=model, profile=dict(leverage=3, margin="cross", variable=False),
                regime="any", variant="base")


@pytest.mark.parametrize("model", engine.MODELS)
def test_private_model_fit_only_uses_prior_labels(model):
    result = engine.Simulator("synthetic").run(job(model))
    assert all(f["last_label"] < f["first_test"] for f in result["fits"])
    assert len(result["fits"]) == (0 if model == "rule" else 2)
    assert result["base"]["count"] == len(result["trades"])
    assert canonical(result)


def test_outer_training_frozen_even_at_midyear():
    result = engine.Simulator("synthetic", True).run(job("logit"))
    a, b = result["fits"]
    assert a["last_label"] == b["last_label"] < result["window"][0]//1000
    assert a["mean"] == b["mean"] and b["brier"] is not None


def test_synthetic_warmup_reproduction_and_split():
    sim = engine.Simulator("synthetic")
    spec = job(style="swing")
    a = sim.run(spec)
    b = sim.run(spec | dict(rule=spec["rule"] | dict(origin="human")))
    assert a["trades"] == b["trades"] and a["base"] == b["base"]
    assert a["trades"]
    assert all(t["exit"] < a["window"][-1] for t in a["trades"])
    assert all(not t["signal"] < a["window"][1] <= t["exit"] for t in a["trades"])


def test_signal_cache_is_independent_of_filters_and_money():
    sim = engine.Simulator("synthetic")
    original = sim.run(job())
    filtered = sim.run(job("logit") | {"regime":"aligned"})
    assert filtered["signals"] != original["signals"]
    assert sim.run(job())["trades"] == original["trades"]
    assert sim.run(job(side="short"))["signals"] != original["signals"]


def test_registered_selection_and_block_uncertainty():
    good = dict(count=30, rate=.02, drawdown=.04, gross=400, liquidation=0, without_best=.01,
                halves=[dict(net=.01, count=15)]*2)
    outcome = analytics.judge(good, good)
    assert outcome["eligible"] and outcome["score"] == pytest.approx(.01)
    for change in (dict(count=29), dict(rate=0), dict(drawdown=.16), dict(liquidation=1), dict(without_best=0)):
        assert not analytics.judge(good | change, good)["eligible"]
    winners = [outcome | dict(ordinal=i, signature=i//2) for i in reversed(range(10))]
    assert analytics.freeze(winners) == [0, 2, 4]
    assert analytics.uncertainty([np.arange(6)]*20)["blocks"] == 0
    assert analytics.uncertainty([np.arange(70)])["blocks"] == 10
