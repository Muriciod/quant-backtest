"""Frontera de investigación. Ninguna prueba requiere una serie de mercado real."""
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal as D
from pathlib import Path

import numpy as np
import pytest

from quant_backtest.data import Candle, MarketData, load_market


def test_digest_checked_before_ohlcv_parser(tmp_path):
    path = tmp_path / "ohlcv.csv"
    path.write_bytes(b"no son las velas autorizadas")
    with pytest.raises(ValueError, match="SHA-256"):
        load_market(path, "BTCUSDT", "1h", expected_sha256="0" * 64)


@pytest.mark.parametrize("field,value", [
    ("source", "oi-0220"), ("source", "live"), ("assets", ["BTC", "BTC"]),
    ("assets", ["BTC", "NEAR"]), ("models", ["tree"]), ("features", ["oi"]),
    ("target", "return"), ("horizon", 8), ("interval", "15m"), ("year", 2025),
    ("path", "../2025"), ("seed", 28), ("entry_fee", 0), ("trials", 100),
    ("expression", "exec('pass')"), ("strategy", "ema_crossover"), ("phase", "C"),
])
def test_asd_rejects_any_expansion_of_authorization(field, value):
    from quant_terminal.discovery.config import experiment
    with pytest.raises(ValueError):
        experiment({"source": "asd", field: value})


def test_only_allowlisted_spot_file_read_even_if_altered(tmp_path, monkeypatch):
    from quant_terminal.discovery.data import prepare
    path = tmp_path / "market-data/processed/BTCUSDT/1h/2022-01-01_2023-01-01/ohlcv.csv"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"broken")
    original = Path.open
    reads = []

    def audited(self, *args, **kwargs):
        reads.append(self)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "open", audited)
    with pytest.raises(ValueError, match="SHA-256"):
        prepare({"source": "asd"}, tmp_path)
    assert reads == [path]


def test_spot_rejects_hardlinked_input_before_reading_any_bytes(tmp_path, monkeypatch):
    from quant_terminal.discovery.data import prepare
    source = tmp_path / "fuente-ajena"
    source.write_bytes(b"no consultar")
    path = tmp_path / "market-data/processed/BTCUSDT/1h/2022-01-01_2023-01-01/ohlcv.csv"
    path.parent.mkdir(parents=True)
    path.hardlink_to(source)
    monkeypatch.setattr(Path, "read_bytes", lambda self: pytest.fail("Se abrió una entrada enlazada."))
    with pytest.raises(ValueError, match="contado"):
        prepare({"source": "asd"}, tmp_path)


@pytest.fixture(scope="module")
def panel():
    from quant_terminal.discovery.data import prepare
    return prepare({}, None)


def test_columns_are_causal_and_separate_from_future_targets(panel):
    from quant_terminal.discovery.data import labels, keys
    assert keys(panel.config) == ["log1", "log6", "range12", "rms24", "volume24", "sin", "cos"]
    bars = panel.markets[0].candles
    p = panel.x[24, 0]
    assert p[0] == pytest.approx(10000 * np.log(float(bars[24].close / bars[23].close)))
    assert p[1] == pytest.approx(10000 * np.log(float(bars[24].close / bars[18].close)))
    low = min(b.low for b in bars[12:24])
    high = max(b.high for b in bars[12:24])
    assert p[2] == pytest.approx(float((bars[24].close - low) / (high - low)))
    assert p[4] == pytest.approx(float(24 * bars[24].volume / sum(b.volume for b in bars[:24])))
    assert p[5] == pytest.approx(np.sin(np.pi / 12))
    assert not panel.x.flags.writeable
    y = labels(panel, 24, 36)
    assert y.shape == (6, 2)
    assert y[0, 0] == (bars[30].open > bars[26].open)
    assert panel.clock[0] == [946774800, 946778400, 946792800]


def test_future_injection_and_calendar_tampering_are_detected(panel):
    from quant_terminal.discovery.data import audit_prefix, assemble
    contaminated = panel.x.copy()
    contaminated[95, 0, 0] = panel.x[96, 0, 0]
    with pytest.raises(ValueError, match="futuro"):
        audit_prefix(panel.config, panel.markets, contaminated, 96)
    market = panel.markets[0]
    for when in (datetime(2025, 1, 1, tzinfo=UTC), datetime(2024, 1, 1, tzinfo=UTC),
                 datetime(2000, 1, 1, 1, tzinfo=UTC), datetime(2000, 1, 1)):
        changed = replace(market.candles[0], timestamp=when)
        with pytest.raises(ValueError):
            assemble(panel.config, (replace(market, candles=(changed,) + market.candles[1:]), panel.markets[1]))


def test_nested_folds_and_purge_use_calendar_not_asset_count(panel):
    from quant_terminal.discovery.data import windows, labels
    assert windows({"source": "asd"}, 0) == ((3360, 4440), (4440, 5520), (5520, 6600))
    assert windows({"source": "asd"}, 2)[-1] == (7680, 8760)
    first, second, outer = windows(panel.config, 0)
    assert (first, second, outer) == ((360, 552), (552, 744), (744, 936))
    assert labels(panel, 24, 360).shape == (330, 2)
    assert panel.clock[329][-1] < int(panel.markets[0].candles[360].timestamp.timestamp())
    assert panel.clock[330][-1] == int(panel.markets[0].candles[360].timestamp.timestamp())


def test_grid_boundaries_and_exact_complexity():
    from quant_terminal.discovery.models import grid
    from quant_terminal.discovery.config import digest
    rules = grid({"source": "asd"})
    assert len(rules) == len({digest({k:v for k,v in item.items() if k != "number"}) for item in rules}) == 16
    assert [r["model"] for r in rules[:4]] == ["logit", "boost", "logit", "boost"]
    assert rules[0]["complexity"] == 5 and rules[-1]["complexity"] == 79
    assert rules[0]["threshold"] == .54 and rules[-1]["min_rms"] == 20
    assert grid({"trials": 3}) == grid({})[:3]
    assert all(r["family"] == "ASD-01" for r in rules)
    assert len(grid({"features": ["price"], "models": ["tree"]})) == 4


@pytest.mark.parametrize("model,target", [("logit","up"), ("boost","up"), ("tree","cost"), ("ridge","return")])
def test_fit_uses_purged_train_only_and_prefix_prediction_is_invariant(model, target):
    from quant_terminal.discovery.data import prepare, assemble
    from quant_terminal.discovery.models import grid, fit
    series = prepare(dict(models=[model], target=target, features=["activity"]), None)
    rule = grid(series.config)[0]
    values, info = fit(series, rule, 360, 552)
    assert values.shape == (186, 2) and info["samples"] == 660
    assert info["mean"] == pytest.approx(series.x[24:354].reshape(-1, 7).mean(axis=0))
    assert info["scale"] == pytest.approx(series.x[24:354].reshape(-1, 7).std(axis=0))
    assert sum(info["importance"].values()) == pytest.approx(1)
    changed = []
    for m in series.markets:
        future = tuple(replace(c, high=c.high*2, close=c.close*2) for c in m.candles[405:])
        changed.append(replace(m, candles=m.candles[:405]+future))
    same, other_info = fit(assemble(series.config, tuple(changed)), rule, 360, 552)
    assert info == other_info
    np.testing.assert_array_equal(values[:45], same[:45])
    repeated, _ = fit(series, rule, 360, 552)
    np.testing.assert_array_equal(values, repeated)


@pytest.mark.parametrize("interval", ["1m","5m","15m","30m","1h","4h","1d"])
def test_cross_features_and_structure_preserve_clock(interval):
    from quant_terminal.discovery.data import prepare, keys
    p = prepare(dict(features=["structure","relative"], assets=["ETH","NEAR"], interval=interval), None)
    assert p.x.shape == (1320, 2, 9)
    assert p.clock[1][0] - p.clock[0][0] == int(p.markets[0].interval.total_seconds())
    assert np.allclose(p.x[24:,:,keys(p.config).index("relative")].sum(axis=1), 0)
    assert np.isfinite(p.x[24:]).all()


@pytest.mark.parametrize("options", [dict(interval="1d", scenario="signal"),
                                     dict(interval="1d", scenario="partial"),
                                     dict(assets=["ETH"], scenario="partial")])
def test_synthetic_signal_requires_identifiable_clock_and_universe(options):
    from quant_terminal.discovery.config import experiment
    with pytest.raises(ValueError, match="señal"):
        experiment(options)


def test_incompatible_targets_and_synthetic_metadata_rejected():
    from quant_terminal.discovery.config import experiment
    for bad in (dict(models=["logit", "ridge"]), dict(target="return"), dict(features=["future"]),
                dict(assets=["NEAR"], features=["relative"]), dict(seed=True), dict(trials=0),
                dict(models=[]), dict(models=["tree", "tree"]), dict(interval="1s"), dict(year=2025)):
        with pytest.raises(ValueError):
            experiment(bad)


def market_fixture(prices, volume=20000):
    initial = datetime(2000, 1, 1, tzinfo=UTC)
    bars = tuple(Candle(initial+timedelta(hours=i), *([D(p)]*4), D(volume))
                 for i,p in enumerate(prices))
    return MarketData("BTCUSDT", timedelta(hours=1), bars, "synthetic")


def test_delayed_fill_exact_costs_risk_and_entry_exit_clocks():
    from quant_terminal.discovery.evaluation import simulate
    m = market_fixture([100, 300, 100, 105, 105, 105, 110, 1])
    result = simulate((m,), np.array([[True], [False]]), 4, "base")
    base = result["metrics"]
    # Compra a 100,05 y venta a 109,945 con comisiones de 1 y 0,12 % del cobro.
    q = 1000 / 100.05
    expected = 109.945*q*.9988 - 1001
    assert base["gross"] == pytest.approx(10*q/5000)
    assert base["net"] == pytest.approx(expected/5000)
    assert base["fees"] == pytest.approx(1 + 109.945*q*.0012)
    assert base["spread"] == pytest.approx(q*210*.0001)
    assert base["slippage"] == pytest.approx(q*210*.0004)
    assert base["exposure"] == .5 and base["count"] == 1
    deal, = result["trades"]
    assert (deal["signal"], deal["entry"], deal["exit"]) == (946688400, 946692000, 946706400)
    assert deal["net"] == pytest.approx(expected)
    assert len(result["orders"]) == 2
    assert result["curve"][-1][1] == pytest.approx(5000 + expected)
    assert simulate((m,), np.array([[True],[False]]), 4, "adverse")["metrics"]["net"] < base["net"]


def test_declines_insufficient_liquidity_and_stops_after_large_gap():
    from quant_terminal.discovery.evaluation import simulate
    m = market_fixture([100]*24, 5)
    row = simulate((m,), np.ones((18,1), dtype=bool), 4, "base")
    assert row["metrics"]["liquidity_skips"] == 18 and not row["trades"]
    m = market_fixture([100]*3 + [40]*21, 50000)
    row = simulate((m,), np.ones((18,1), dtype=bool), 4, "base")
    assert row["metrics"]["risk"] and row["metrics"]["count"] == 1
    assert row["metrics"]["drawdown"] > .12
    assert row["metrics"]["net"] < 0


def test_no_position_roll_or_reinvestment_across_assets():
    from quant_terminal.discovery.evaluation import simulate
    m = market_fixture([100]*24)
    a = simulate((m, replace(m, symbol="ETHUSDT")), np.ones((18,2), dtype=bool), 4, "base")
    assert len(a["trades"]) == 8
    assert a["metrics"]["gross"] == 0 and a["metrics"]["net"] < 0
    assert sum(a["gross_days"]) == pytest.approx(0, abs=1e-12)
    assert all(o["notional"] == "1000" for o in a["orders"] if o["side"] == "buy")


def test_selection_disallows_future_results_and_lucky_single_trade(panel):
    from quant_terminal.discovery.evaluation import internal, external, select
    from quant_terminal.discovery.models import grid
    row = internal(panel, 0, grid(panel.config)[0])
    with pytest.raises(ValueError):
        select([external(panel, 0, None)])
    assert select([dict(row, eligible=False, score=999999)]) is None
    assert len(row["windows"]) == 2
    assert row["windows"][0]["fit"]["samples"] == 660
    assert row["windows"][1]["fit"]["samples"] == 1044
    assert row["windows"][1]["prediction"]["observations"] == 372
    assert row["windows"][0]["prediction"]["constant"] == .25
    assert row["metrics"]["costs"] == pytest.approx(row["metrics"]["gross"] - row["metrics"]["net"])


def test_utility_penalizes_rotation_drawdown_and_exposure():
    from quant_terminal.discovery.evaluation import utility
    assert utility(dict(net=.01, adverse=0, passive=.004, drawdown=.004, turnover=2, exposure=.25)) == pytest.approx(15.5)


def test_all_nested_choices_frozen_before_evaluation_and_reproducible(panel):
    from quant_terminal.discovery.data import windows, assemble
    from quant_terminal.discovery.evaluation import internal, external, select
    from quant_terminal.discovery.models import grid
    from quant_terminal.discovery.config import digest
    for fold in range(3):
        start, stop = windows(panel.config, fold)[-1]
        changed = []
        for m in panel.markets:
            future = tuple(replace(c, low=c.low/2, open=c.open/2) for c in m.candles[start:])
            changed.append(replace(m, candles=m.candles[:start]+future))
        alternative = assemble(panel.config, tuple(changed))
        rows = [internal(panel, fold, r) for r in grid(panel.config)[:2]]
        again = [internal(alternative, fold, r) for r in grid(panel.config)[:2]]
        assert digest(rows) == digest(again)
        chosen = select(rows)
        assert chosen == select(list(reversed(again)))
        result = external(panel, fold, chosen)
        assert result["stage"] == "external" and result["rule"] == chosen
        assert len(result["windows"]) == 1
        assert result["windows"][0]["bounds"] == [start, stop]
        assert result["windows"][0]["metrics"]["excess"] == pytest.approx(
            result["metrics"]["net"] - result["metrics"]["passive"])


def test_known_signal_differs_from_noise_without_choosing_a_model_by_its_result():
    from quant_terminal.discovery.data import prepare
    from quant_terminal.discovery.models import fit, grid, predictive
    errors = {}
    for scenario in ("signal", "iid"):
        p = prepare(dict(features=["activity"], scenario=scenario, seed=26999), None)
        pred, info = fit(p, grid(p.config)[0], 744, 936)
        errors[scenario] = predictive(p, pred, info, 744, 936)["error"]
    assert errors["signal"] < .15 and errors["iid"] > .20


@pytest.mark.parametrize("model", ["tree","logit","boost","ridge"])
def test_target_costs_and_scores_remain_finite_for_synthetic_models(model):
    from quant_terminal.discovery.config import canonical
    from quant_terminal.discovery.data import prepare, labels
    from quant_terminal.discovery.models import grid
    from quant_terminal.discovery.evaluation import internal
    target = "return" if model == "ridge" else "cost"
    p = prepare(dict(models=[model], target=target, features=["structure"], horizon=2), None)
    row = internal(p, 0, grid(p.config)[0])
    assert canonical(row)
    first = p.markets[0].candles
    pb = 10000*(float(first[28].open/first[26].open)-1)
    assert labels(p, 24, 29)[0,0] == pytest.approx(pb if target == "return" else int(pb > 32.05))
    assert row["windows"][0]["prediction"]["metric"] == ("MSE" if target == "return" else "Brier")


def test_selection_and_joint_classification_are_not_equivalent():
    from quant_terminal.discovery.evaluation import (
        _result, classify, select, OVERFIT, UNSTABLE, COSTS, CANDIDATE, DATA, RISK,
    )
    from quant_terminal.discovery.models import grid
    rule = grid({})[0]
    m = dict(count=6, net=.01, gross=.02, adverse=.002, costs=.01, passive=.004, excess=.006,
             adverse_excess=.001, risk=False, drawdown=.01, turnover=2., exposure=.2,
             concentration=.2, sharpe=2.)
    w = dict(metrics=m, prediction=dict(error=.22, constant=.25))
    ok = _result(0, "internal", rule, [w,w])
    assert classify(ok, _result(0,"external",rule,[w])) == CANDIDATE
    for change, reason in ((dict(count=1),DATA), (dict(risk=True),RISK), (dict(adverse=-.01),COSTS),
                           (dict(concentration=.61),UNSTABLE), (dict(excess=.0008),UNSTABLE)):
        bad = dict(w, metrics=m | change)
        inside = _result(0,"internal",rule,[w,bad])
        assert inside["state"] == reason
        assert classify(ok, _result(0,"external",rule,[bad])) == (OVERFIT if reason == UNSTABLE else reason)
        assert classify(inside, _result(0,"external",rule,[w])) == reason
    assert select([ok, dict(ok,rule=grid({})[1])]) == rule
    with pytest.raises(ValueError):
        select([ok, dict(ok,fold=1)])


def test_individual_account_drawdown_preserved_even_if_masked_by_other_account():
    from quant_terminal.discovery.evaluation import simulate
    rising = market_fixture([100]*3 + [160]*21)
    falling = replace(market_fixture([100]*3 + [40]*21), symbol="ETHUSDT")
    row = simulate((rising,falling),np.ones((18,2),dtype=bool),4,"base")
    assert row["metrics"]["risk"] and row["metrics"]["drawdown"] < .08
    assert row["metrics"]["account_drawdown"]["ETHUSDT"] > .12


def test_gap_or_extra_signals_fail_closed_and_do_not_erase_costs(panel):
    from quant_terminal.discovery.evaluation import simulate
    from quant_terminal.discovery.data import prepare
    with pytest.raises(ValueError):
        simulate(panel.markets, np.ones((1320,2)),4,"base")
    with pytest.raises(ValueError):
        prepare(dict(source="asd",scenario="iid"), None)
    with pytest.raises(ValueError):
        simulate(panel.markets, np.ones((1314,2)),4,"free")
