from decimal import Decimal as D

import numpy as np
import pandas as pd
import pytest

from quant_backtest.data import Candle
from research import study_0120 as study
from research.um_0120 import DAY, END, START
from research.um import EPOCH, MS


def bar(i, close=100, quote=10_000_000, *, opening=100):
    return Candle(EPOCH+(START+i*DAY)*MS, D(opening), D(max(opening,close)), D(min(opening,close)),
                  D(close), D(100000), D(quote), 100)


def market(n=20, days=22):
    return {f"A{i:02}USDT": {START+j*DAY: bar(j, 100+i if j == 19 else 100, opening=100+i if j==21 else 100)
                              for j in range(days)} for i in range(n)}


def test_prior_close_only_and_frozen_seven_day_signal():
    marks = market()
    d = START+20*DAY
    marks["A19USDT"][d-8*DAY] = bar(12, 50)
    ranks, _ = study.select(marks, {})
    assert not ranks.get(d-DAY)
    assert ranks[d][-1].strength == D("1.38")
    assert len(ranks[d]) == 20 and ranks[d][-1].group == 5
    truncated = {s: {t:c for t,c in m.items() if t<d} for s,m in marks.items()}
    assert study.select(truncated, {})[0][d] == ranks[d]
    marks["A19USDT"][d] = bar(20, 1, 1, opening=7)
    assert study.select(marks, {})[0][d] == ranks[d]


def test_delisted_contract_is_retained_and_loss_keeps_original_weight():
    marks = market()
    d = START+20*DAY
    symbols = marks.pop("A19USDT")
    symbols.pop(d+DAY)
    symbols[d] = bar(20, 1)
    marks["DEADUSDT"] = symbols
    expiry = {"DEADUSDT": d+DAY//2}
    ranks, _ = study.select(marks, expiry)
    assert ranks[d][-1].symbol == "DEADUSDT"
    assert "DEADUSDT" not in [r.symbol for r in ranks[d+DAY]]
    assert len(ranks[d+DAY]) == 19
    dated = study.outcomes(d, ranks[d], marks, expiry)
    assert dated[-1].status == "terminal" and dated[-1].result == D("-0.99")
    row = study.cross_section(dated)
    assert row["q5"] == pytest.approx((16+17+18-99)*25)
    assert row["q1"] == pytest.approx(150)
    assert row["forced"] == 1


def test_entry_absence_stays_in_rank_and_cash_does_not_promote_fifth_name():
    m = market(21)
    d = START+20*DAY
    m["A20USDT"].pop(d)
    ranked = study.select(m, {})[0][d]
    after = study.outcomes(d, ranked, m, {})
    assert after[-1].status == "unfilled" and after[-1].result is None
    assert study.cross_section(after)["q5"] == pytest.approx((17+18+19)*25)
    assert [r.group for r in ranked].count(5) == 4


def test_rolling_liquidity_bounds_new_listing_and_gap_restarts_clock():
    m = market(5, days=45)
    d = START+20*DAY
    m["A00USDT"][d-DAY] = bar(19, quote=5_000_000)
    m["A01USDT"][d-DAY] = bar(19, quote=4_999_999)
    for i in range(11):
        m["A02USDT"][START+i*DAY] = bar(i, quote=9_999_999)
    m["A03USDT"].pop(d-4*DAY)
    m["A04USDT"].pop(START)
    ranks, _ = study.select(m, {})
    names = lambda t: {v.symbol for v in ranks[t]}
    assert names(d) == {"A00USDT"}
    assert "A03USDT" not in names(d+16*DAY)
    assert "A03USDT" in names(d+17*DAY)
    assert "A04USDT" in names(d+DAY)
    assert all(x.group is None for x in ranks[d])


def test_no_priority_in_ties_or_selection_and_indices_are_omitted():
    m = market(20)
    d = START+20*DAY
    m["BTCUSDT"] = m["A02USDT"].copy()
    m["ETHUSDT"] = m["A02USDT"].copy()
    m["NEARUSDT"] = m["A02USDT"].copy()
    m["NEARUSDT"].pop(START)
    m["DOTECOUSDT"] = m["A19USDT"].copy()
    ranks = study.select(m, {})[0][d]
    assert len(ranks) == 22 and ranks[2].midrank == ranks[3].midrank == ranks[4].midrank == 4
    assert [x.symbol for x in ranks[2:5]] == ["A02USDT", "BTCUSDT", "ETHUSDT"]
    assert ranks[4].group == 2 and not any(r.symbol.startswith("NEAR") for r in ranks)


def test_holdout_guard_includes_exit_and_rejects_unaligned_clocks():
    with pytest.raises(ValueError):
        study.outcomes(END-DAY, [], {}, {})
    with pytest.raises(ValueError):
        study.select({"ETHUSDT": {END: bar(0)}}, {})
    with pytest.raises(ValueError):
        study.select({"ETHUSDT": {START+1: bar(0)}}, {})


def test_perfect_rank_ic_groups_and_weak_minus_strong_cost_independent():
    m = market()
    d = START+20*DAY
    ranks = study.select(m, {})[0][d]
    out = study.outcomes(d, ranks, m, {})
    row = study.cross_section(out)
    assert row["ic"] == pytest.approx(1)
    assert [row[f"q{i}"] for i in range(1,6)] == pytest.approx([150,550,950,1350,1750])
    assert row["spread"] == pytest.approx(1600)


def test_monthly_blocks_share_draws_but_keep_day_weight_and_calendar_gaps():
    dates = pd.to_datetime(["2020-01-01","2020-01-02","2020-03-01","2020-04-01",
                            "2020-05-01","2020-06-01","2020-07-01"], utc=True)
    frame = pd.DataFrame({"x": [0,0,7,7,7,7,7]}, index=dates)
    frame["y"] = -frame.x
    a = study.intervals(frame)
    assert a["x"][0] == pytest.approx(-a["y"][1])
    assert a["x"][1] == pytest.approx(-a["y"][0])
    assert a["x"][1] == pytest.approx(7)
    assert study.intervals(frame.iloc[:6])["x"] == (None, None)
    assert a == study.intervals(frame)


def test_correlation_uses_only_pairwise_coeligible_returns():
    data = pd.DataFrame({"A": np.arange(62), "B": -np.arange(62, dtype=float),
                         "C": np.arange(62, dtype=float)})
    data.loc[:2,"C"] = np.nan
    data.loc[0,"B"] = np.nan
    pairs = study.pairs(data)
    assert len(pairs) == 1
    assert pairs.iloc[0].days == 61 and pairs.iloc[0].correlation == pytest.approx(-1)


def test_regime_and_rank_ignore_btc_move_after_the_open():
    prices = {START+i*DAY: bar(i, 100+i) for i in range(24)}
    d = START+21*DAY
    before = study.regimes(prices)[d]
    assert before[:2] == ("bull", "low")
    prices[d] = bar(21, 1)
    assert study.regimes(prices)[d] == before
    assert study.regimes(prices)[d+DAY][:2] == ("bear", "high")
    prices.pop(d-9*DAY)
    assert study.regimes(prices)[d][0] == "warmup"


def test_beta_can_remain_nonzero_with_balanced_exposure():
    y = pd.Series([2., 4., 6., 8.])
    x = pd.Series([-1.,0.,1.,2.])
    assert study.btc_dependence(y, x) == pytest.approx((1,2))
    assert study.btc_dependence(y, x*0) == (None,None)


def test_passive_btc_uses_spot_archives_only_before_reserve():
    relevant = list(study.spot_archives())
    assert all(a.pair == "BTCUSDT" and a.interval == "1d" and a.start.year < 2025 for a in relevant)
    assert len(relevant) == 64 and relevant[-1].period == "2024-12"


def test_favorable_requires_all_bounds_and_yearly_stability():
    good = pd.DataFrame({"year": [2020,2021,2022], "days": [120,365,365],
                         "ic":[.01,.02,-.01], "spread":[5.,4.,-1.], "net":[1.,2.,-3.]})
    ci = {k:(np.float64(.001),2.) for k in ("ic","spread","net")}
    assert all(type(v) is bool for v in study.decision(good,ci,True)["checks"].values())
    assert study.decision(good,ci,True)["favorable"]
    assert not study.decision(good,ci,False)["favorable"]
    for k in ci:
        assert not study.decision(good,dict(ci,**{k:(-.001,2.)}),True)["favorable"]
        assert not study.decision(good.assign(**{k:[1.,-1.,-1.]}),ci,True)["favorable"]


def test_positive_means_must_coincide_in_a_majority_of_qualifying_years():
    from research import verify_0120 as verify
    annual = pd.DataFrame({"days":[365,365,365,89],"ic":[1.,1.,-1.,1.],
                           "spread":[1.,-1.,1.,1.],"net":[-1.,1.,1.,1.]})
    limits = {k:(0.001,1.) for k in ("ic","spread","net")}
    primary = study.decision(annual,limits,True)
    assert not primary["favorable"]
    assert not primary["checks"]["joint_majority"]
    ci = pd.DataFrame.from_dict(limits,orient="index",columns=["low","high"])
    assert verify.criteria(annual,ci,True) == primary["checks"]


def test_settlement_registry_stops_at_effective_time_not_original_announcement():
    times, sources = study.read_settlements()
    assert set(sources) == set(times)
    assert str(EPOCH+times["AKROUSDT"]*MS) == "2022-05-27 07:00:00+00:00"
    assert "OMGUSDT" not in times
    assert max(times.values()) < END


def test_calendar_retains_empty_days_before_and_during_study():
    m = market(20, days=25)
    m["BTCUSDT"] = m.pop("A10USDT")
    d = START+20*DAY
    ranks, audit = study.select(m, {})
    ranks.pop(d+DAY)
    summary, observed, calendar = study.diagnose(m, {}, ranks, d+3*DAY)
    assert len(summary) == 4 and len(observed) == 3
    assert pd.isna(summary.iloc[1].spread) and not summary.iloc[1].active
    assert len(calendar) == 24 and calendar.eligible.max() == 20
    assert len(audit) == 25*20
    m["BTCUSDT"].pop(d+4*DAY)
    with pytest.raises(ValueError, match="BTC"):
        study.diagnose(m, {}, ranks, d+3*DAY)


def test_contract_life_does_not_assume_last_observation_is_delisting():
    from research.report_0120 import lifetimes
    d = START+20*DAY
    m = {"AUSDT":{START:bar(0), START+DAY:bar(1), d:bar(20)}}
    episodes = lifetimes(m, {})
    assert len(episodes) == 2
    assert episodes[0]["days"] == 2 and episodes[0]["end_reason"] == "gap"
    assert episodes[1]["end_reason"] == "unknown"
    assert lifetimes(m, {"AUSDT": d+DAY//2})[-1]["end_reason"] == "settled"


def test_compressed_audit_is_deterministic_and_preserves_decimal(tmp_path):
    from research.report_0120 import compressed
    import gzip
    for name in ("a","b"):
        with compressed(tmp_path / name, ["value"]) as emit:
            emit((D("0.002100"),))
    assert (tmp_path/"a").read_bytes() == (tmp_path/"b").read_bytes()
    assert gzip.decompress((tmp_path/"a").read_bytes()) == b"value\n0.002100\n"


def test_summary_counts_dates_not_coins_excludes_cash_only_from_prediction():
    dates = pd.date_range("2021-01-01", periods=3, tz="UTC")
    daily = pd.DataFrame({"active":[True,False,True],"eligible":[20,19,100],
                          "ic":[.2,np.nan,-.1],"spread":[30,np.nan,-20],
                          "forced":[0,np.nan,1],"unfilled":[0,np.nan,0],
                          "btc":[2,0,1],"trend":["bull"]*3,"volatility":["low"]*3,
                          **{f"q{i}":[i,np.nan,i+1] for i in range(1,6)}},index=dates)
    main = pd.DataFrame({"net":[4,-1,0],"missing":[0,0,0],"estimates":[0,0,0]},index=dates)
    stats = study.periods(daily, main)
    overall = stats.iloc[0]
    assert overall.days == 2 and overall.calendar == 3
    assert overall.ic == pytest.approx(.05)
    assert overall.spread == 5 and overall.net == 1
    assert stats.loc[stats.period=="clean","net"].item() == 4


def test_refuse_to_overwrite_existing_directory(tmp_path):
    with pytest.raises(FileExistsError):
        study.run(tmp_path)


def test_passive_benchmark_returns_do_not_grow_with_old_gains():
    dates = pd.date_range("2020-01-01", periods=3)
    daily = pd.DataFrame({"btc_spot":[10000.,0.,10000.],"btc":[10000.,0.,10000.]},index=dates)
    net = study.passive_returns(daily.btc_spot)
    assert net.iloc[0] == pytest.approx((2/(1.0002*1.0005)-1)*1e4)
    assert net.iloc[1] == 0
    assert net.iloc[2] == pytest.approx((2*.9998*.9995-1)*1e4)
    assert daily.btc_spot.iloc[0] == 10000
