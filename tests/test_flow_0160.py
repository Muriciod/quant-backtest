from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from research.flow_0160 import (START, STEP, END, PROTOCOL, features, aggregate, interest)
from research.micro_data_0140 import digest
from research.study_0160 import (decision, economics, forecast, inference, payments,
                                 targets, run)


def bars():
    t = pd.date_range(START + STEP, periods=40, freq=STEP)
    return pd.DataFrame(dict(open=100, high=102, low=99, close=101, volume=10,
                             buy=8, quote=1010), index=t)


def test_registration():
    assert digest(Path("docs/protocolo-0.16.0.md")) == PROTOCOL


def test_previous_rms_and_sign():
    x = bars()
    x.loc[x.index[20], ["close", "volume", "buy"]] = [102, 20, 4]
    f = features(x)
    assert f.score.iloc[:20].isna().all()
    assert f.score.iloc[20] == pytest.approx(.2)
    assert f.delta.iloc[20] == pytest.approx(-.6)
    assert f.rvol.iloc[20] == 2
    assert f.sigma.iloc[20] == pytest.approx(100)
    assert f.sigma.iloc[21] == pytest.approx(np.sqrt(11500))
    assert f.score.iloc[22] < 0
    x.iloc[21:] = 1
    pd.testing.assert_frame_equal(features(x).iloc[:21], f.iloc[:21])


def test_flat_and_missing():
    x = bars()
    x.iloc[:20, x.columns.get_loc("close")] = 100
    x.loc[x.index[21], "close"] = 100
    x.loc[x.index[22], "volume"] = 0
    f = features(x)
    assert np.isnan(f.score.iloc[20])
    assert f.score.iloc[21] == pytest.approx(-.6)
    assert np.isnan(f.score.iloc[22])


@pytest.mark.parametrize("error", ["gap", "duplicate", "outside", "offset"])
def test_clock(error):
    x = bars()
    if error == "gap":
        x = x.drop(x.index[10])
    elif error == "duplicate":
        x = pd.concat([x, x.iloc[-1:]])
    elif error == "outside":
        x.index += END-START
    else:
        x.index += pd.Timedelta(seconds=1)
    with pytest.raises(ValueError, match="reloj"):
        features(x)


@pytest.mark.parametrize(("field", "bad"), [("buy", 11), ("open", 103), ("close", np.nan)])
def test_minute_integrity(field, bad):
    b = pd.concat([bars()]*36, ignore_index=True).assign(trades=5, buy_quote=808)
    h = pd.DataFrame(dict(perp_volume=[600]*24))
    assert aggregate(b, h).volume.tolist() == [50]*288
    b[field] = b[field].astype(float)
    b.loc[12, field] = bad
    with pytest.raises(ValueError, match="minutos"):
        aggregate(b, h)


def test_oi_gaps_and_delay(monkeypatch):
    t = pd.date_range(START, periods=5, freq=STEP)
    data = pd.DataFrame(dict(create_time=t, sum_open_interest=[2, 3, 0, 5, 4], symbol="BTCUSDT"))
    monkeypatch.setattr(pd, "read_csv", lambda path: data)
    args = ("BTCUSDT", "2023-11-01")
    np.testing.assert_allclose(interest(*args, t+STEP), [np.nan, .5, np.nan, np.nan, -.2])
    with pytest.raises(ValueError):
        interest(*args, t)


def test_no_splice_or_shortened_horizon():
    x = bars().assign(symbol="s", run=1, score=.1)
    x.loc[x.index[6], "close"] = 102
    x.loc[x.index[10]:, "run"] = 2
    y = targets(x.rename_axis("time").reset_index())
    assert len(y) == 28
    assert y.time.iloc[4] == x.index[10]
    assert y.y.iloc[0] == pytest.approx(10000/101)


def test_purge_and_no_future_labels():
    t = pd.date_range("2023-11-30 20:00", periods=50, freq=STEP, tz="UTC")
    x = pd.DataFrame(dict(time=t, month=t.strftime("%Y-%m"), y=np.arange(50)))
    x.loc[49, "time"] = pd.Timestamp("2024-01-01", tz="UTC")
    x.loc[49, "month"] = "2024-01"
    x[["delta", "move", "score"]] = np.random.default_rng(1).normal(size=(50, 3))
    before, fits = forecast(x)
    assert fits[0]["n"] == 42 and before.p_mean.iloc[0] == 20.5
    x.loc[42:, "y"] = 12345
    after, _ = forecast(x)
    pd.testing.assert_series_equal(before.filter(regex="^p_").iloc[0],
                                   after.filter(regex="^p_").iloc[0])


def test_payment_boundaries_and_net():
    t = pd.date_range(START, periods=8, freq=STEP)
    flows = pd.DataFrame([dict(paid_at=t[6], rate="0.001", payment_mark="100")])
    assert payments(t, flows).tolist() == [Decimal("-.1")]*6 + [0, 0]
    flows["paid_at"] += pd.Timedelta(milliseconds=1)
    assert payments(t, flows).tolist() == [0] + [Decimal("-.1")]*6 + [0]
    x = pd.DataFrame(dict(y=[20]*3, funding=-10, fee=10.01))
    costs = economics(x, pd.Series([.5, -.5, 0]))
    np.testing.assert_allclose(costs.base, [-1.005, -11.005, 0])
    np.testing.assert_allclose(costs.stress, [-3.505, -13.505, 0])


def test_bootstrap_replicable_and_synchronized():
    d = pd.date_range("2023-12-01", periods=14).strftime("%Y-%m-%d")
    x = pd.DataFrame(dict(day=d, score=1., y=2., gain=1., size=1., gross=2.,
                          after=-8., base=-10., stress=-15.))
    pair = pd.concat([x, x.assign(score=-1., y=-2., gain=-1.)])
    ci = inference(pair)
    assert ci == inference(pair)
    assert ci["gain"] == dict(low=0, high=0, value=0)
    assert ci["slope"]["value"] == 2
    assert decision(ci, pair) == "C"
    with pytest.raises(ValueError, match="discontinuas"):
        inference(pair.drop(index=4))


def test_existing_results_untouched(tmp_path):
    with pytest.raises(FileExistsError):
        run(tmp_path)
