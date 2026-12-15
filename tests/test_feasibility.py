from datetime import date
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from quant_backtest.feasibility import freeze, economics, screen
from quant_backtest.feasibility_events import detect
from quant_backtest.feasibility_power import schedule, simulate

REGISTRY = Path("research/hypotheses")


def example(key):
    path, = REGISTRY.glob(key+"*.json")
    return freeze(path)[0]


def test_registry_version_and_cutoff(tmp_path):
    path, = REGISTRY.glob("intraday*.json")
    config, digest, payload = freeze(path)
    assert config["version"]=="1.0.0" and len(digest)==64
    other=tmp_path/path.name
    other.write_bytes(payload+b"\n")
    assert freeze(other)[1]!=digest
    other.write_bytes(payload.replace(b"2025-01-01",b"2025-01-02"))
    with pytest.raises(ValueError):
        freeze(other)


def test_economics_uses_both_sides():
    row=economics([10,12,5],10)
    retention=(1-.0012)*(1-.0005)/((1+.001)*(1+.0005))
    assert row["break_even_gross_bp"]==pytest.approx(10000*(1/retention-1))
    assert row["gross_for_net_target_bp"]==pytest.approx(10000*(1.001/retention-1))
    assert row["gross_excess_for_net_target_bp"]==pytest.approx(10/retention)


def test_session_detector_uses_only_clock_and_complete_windows():
    x=pd.DataFrame({"timestamp":pd.date_range("2024-01-01",periods=192,freq="15min",tz="UTC")})
    rows=detect(x,example("intraday"))
    assert [r["status"] for r in rows]==["matched","matched"]
    assert str(rows[0]["entry"])=="2024-01-01 13:00:00+00:00"
    assert str(rows[0]["control_entry"])=="2024-01-01 01:00:00+00:00"
    y=x.assign(close=range(192))
    assert detect(y,example("intraday"))==rows
    assert detect(x.iloc[:52],example("intraday"))[0]["status"]=="censored"
    with pytest.raises(ValueError):
        detect(x.drop(index=5),example("intraday"))


def test_compression_selection_reads_only_current_and_past():
    x=pd.DataFrame({"timestamp":pd.date_range("2024-01-01",periods=600,freq="15min",tz="UTC"),
                    "open":100., "high":101., "low":99., "close":100.})
    for i in (120,125,140):
        x.loc[i-16:i-1,["high","low"]]=(100.2,99.8)
        x.loc[i,["high","close"]]=(103,102)
    a=detect(x,example("volatility"))
    x.loc[160:,["high","low","close"]]=(180,90,160)
    b=detect(x,example("volatility"))
    assert any(r["status"]=="unmatched" for r in a)
    assert [r for r in a if r["index"]<150]==[r for r in b if r["index"]<150]


def test_compression_uses_one_older_breakout_control():
    x = pd.DataFrame({"timestamp":pd.date_range("2024-01-01",periods=192,freq="15min",tz="UTC"),
                      "open":100., "high":101., "low":99., "close":100.})
    x.loc[145,["high","close"]]=(103,102)
    x.loc[148:163,["high","low"]]=(100.2,99.8)
    x.loc[164,["high","close"]]=(103,102)
    row, = detect(x,example("volatility"))
    assert row["index"]==164 and row["status"]=="matched"
    assert row["control_entry"]==x.timestamp[146]
    assert row["control_exit"]<row["signal"]


def test_rejects_reserved_frame_even_for_clock_only_rule():
    config = example("intraday")
    timestamps = pd.date_range("2024-12-31",periods=97,tz="UTC",freq="15min")
    with pytest.raises(ValueError,match="2025"):
        detect(pd.DataFrame({"timestamp":timestamps}),config)


def test_power_reproducible_and_missing_inputs_gate():
    daily={date(2018,1,1):2,date(2018,4,1):3}
    profile=schedule(daily,date(2018,1,1),date(2019,1,1))
    assert [row["pairs"] for row in profile]==[2,3,0,0]
    a=simulate(profile,draws=200,seed=1, sigma=120,target=10,critical=2.5,power=.8)
    assert a==simulate(profile,draws=200,seed=1,sigma=120,target=10,critical=2.5,power=.8)
    assert a[0]["effective_pairs"]<6
    assert screen(False,False,False)=="LIMITADA"
    assert screen(True,True,False)=="INVIABLE"
    assert screen(True,True,True)=="VIABLE"


def test_incomplete_cross_section_skips_measurement(monkeypatch,tmp_path):
    from research import preflight_060
    def unexpected(*args):
        raise AssertionError("medición con universo incompleto")
    monkeypatch.setattr(preflight_060,"scan",unexpected)
    result = preflight_060.evaluate(example("cross-sectional"),"hash",None,
                                    {"1d":["BTC/USDT","ETH/USDT"]},tmp_path)
    assert result["classification"]=="LIMITADA"
    assert result["pairs"] is None and result["mde_bp"] is None
