from decimal import Decimal

import numpy as np
import pandas as pd
import pytest

from research import study_0210 as study


def test_open_to_open_and_funding_ties():
    t = pd.date_range("2024-01-01", periods=11, freq="h", tz="UTC")
    bars = pd.DataFrame({"open": [100.]*8+[101.]*3}, index=t)
    bars["paid_at"] = t.where(t.hour % 8 == 0)
    bars["payment_mark"] = 100.
    bars["rate"] = .0001
    sample = t[[0, 7, 8]]
    e = study.economics(bars, sample, [1, 1, -1])
    assert e.gross.tolist() == [0, 100, 0]
    assert e.funding.tolist() == [0, -1, 0]
    assert e.fee.tolist() == [10, Decimal("10.05"), 10]
    assert e.base.tolist() == [-12, Decimal("86.95"), -12]
    assert e.stress.tolist() == [-17, Decimal("81.95"), -17]
    bars.loc[t[8], "paid_at"] += pd.Timedelta(milliseconds=1)
    assert float(study.economics(bars, sample, [0, 0, -1]).funding.iloc[2]) == pytest.approx(100/101)
    assert study.economics(bars, sample, [0, 0, 0]).base.sum() == 0


def test_training_does_not_see_evaluation_labels():
    t = pd.date_range("2023-12-30", periods=70, freq="h", tz="UTC")
    x = pd.DataFrame(np.random.default_rng(5).normal(size=(70, 7)),
                     columns=[*study.CONTROLS, "btc"], index=t)
    y = x.move + 3*x.btc
    predictions, _ = study.forecast(x, y)
    np.testing.assert_allclose(predictions.full, y.iloc[48:], atol=1e-10)
    y.iloc[48:] = 10000
    again, _ = study.forecast(x, y)
    pd.testing.assert_frame_equal(predictions, again)


def test_blocks_keep_paired_daily_shocks_and_empty_days():
    t = pd.date_range("2024-01-01", periods=183, freq="2D", tz="UTC")
    values = np.arange(183.)
    clocks = pd.DataFrame({"base": values, "excess": -values}, index=t)
    ci = study.intervals(clocks)
    assert ci["base"]["value"] == 91
    assert ci["base"]["low"] < 91 < ci["base"]["high"]
    assert ci["base"]["low"] == pytest.approx(-ci["excess"]["high"])


def test_no_labels_after_failed_preflight(tmp_path):
    study.research(tmp_path, {}, {}, False)
    assert '"decision": "B"' in (tmp_path/"decision.json").read_text()


def test_decision_requires_all_checks():
    ci = {k: dict(low=1, value=10, high=15) for k in ("gain", "base", "excess")}
    assert study.classify(ci, 3, [1, 2], 1) == "A"
    assert study.classify(ci, 3, [-1, 2], 1) == "B"
    assert study.classify(ci, 3, [1, 2], 0) == "B"
    ci["base"] = dict(low=-10, value=-5, high=-1)
    assert study.classify(ci, 3, [1, 2], 1) == "C"


def test_plot_from_published_summaries():
    from pathlib import Path
    from xml.etree import ElementTree
    from research.figures_0210 import render

    root = ElementTree.fromstring(render(Path("results/leadlag-0.21.0")))
    labels = list(root.itertext())
    assert all(s in labels for s in ("ETH", "NEAR", "AVAX", "LINK", "Panel"))
    assert "−14,32" in labels
