import pandas as pd
import pytest

from research import verify_0120 as verify


def test_replica_fails_on_missing_added_or_changed_file(tmp_path):
    first = tmp_path / "a"
    second = tmp_path / "b"
    for folder in (first, second):
        folder.mkdir()
        (folder / "panel.csv").write_bytes(b"market\n")
    assert verify.replica(first, second) == 1
    with pytest.raises(ValueError):
        verify.replica(first, first)
    (second / "panel.csv").write_bytes(b"market2\n")
    with pytest.raises(ValueError):
        verify.replica(first, second)
    (second / "panel.csv").write_bytes(b"market\n")
    (second / "extra.json").write_bytes(b"{}")
    with pytest.raises(ValueError):
        verify.replica(first, second)
    with pytest.raises(ValueError):
        verify.replica(second, first)


def test_independent_roll_uses_previous_twenty_days_including_historical_exit():
    dates = pd.date_range("2022-01-01", periods=24)
    volumes = pd.DataFrame({"A": [1e7]*24, "B": [1e7]*24}, index=dates)
    volumes.loc[dates[20],"B"] = 1000.
    active = verify.eligible(volumes, {"A": dates[21]+pd.Timedelta(hours=4)})
    assert not active.iloc[19].any()
    assert list(active.iloc[20]) == [True,True]
    assert list(active.iloc[21]) == [True,False]
    assert list(active.iloc[22]) == [False,True]


def test_independent_money_control_prices_drift_and_final_sale():
    dates = pd.date_range("2024-04-01", periods=2)
    targets = pd.DataFrame({"A":[500.,500.]},index=dates)
    opens = pd.DataFrame({"A":[100.,110.]},index=dates)
    exits = pd.DataFrame({"A":[110.,99.]},index=dates)
    forced = pd.DataFrame({"A":[False,False]},index=dates)
    items = verify.money(targets,opens,exits,forced)
    assert items.gross.tolist() == pytest.approx([50,-50])
    assert items.turnover.tolist() == pytest.approx([500,500])
    assert items.slippage.tolist() == pytest.approx([.1,.1])
    assert items.fees.tolist() == pytest.approx([.25005,.24995])


def test_block_verifier_keeps_cash_days_and_counts_days_not_months():
    dates = pd.to_datetime(["2021-01-01", "2021-01-02", "2021-02-01", "2021-03-01",
                            "2021-04-01", "2021-05-01", "2021-06-01"], utc=True)
    values = pd.DataFrame({"ic": [None, 1, 1, 1, 1, 1, 1],
                           "net": [0, 0, 10, 10, 10, 10, 10]}, index=dates)
    limits = verify.bounds(values)
    assert limits.loc["ic"].tolist() == [1, 1]
    # Tres extracciones de enero incluyen seis ceros y quedan tres dieces.
    assert limits.loc["net"].tolist() == pytest.approx([10/3, 10])
    assert verify.bounds(values.iloc[:-1]).isna().all().all()


def test_independent_decision_checks_years_and_missing_data():
    fields = ["ic", "spread", "net"]
    annual = pd.DataFrame({"days": [89, 90, 100, 100], **{k:[-1,1,1,-1] for k in fields}})
    limits = pd.DataFrame({"low": [1, 1, 1], "high": [2, 2, 2]}, index=fields)
    checks = verify.criteria(annual, limits, True)
    assert len(checks) == 8 and all(checks.values())
    limits.loc["ic", "low"] = 0
    annual.loc[1, "spread"] = 0
    checks = verify.criteria(annual, limits, False)
    assert {k for k,v in checks.items() if not v} == {
        "ic_lower_positive","spread_majority","joint_majority","robust_to_missing"}


def test_inference_checks_claims_including_decision_and_annual_results():
    dates = pd.date_range("2021-01-01", "2021-06-30", tz="UTC")
    data = pd.DataFrame(dict(ic=.1,spread=1.,net=2.,forced=0,unfilled=0,estimates=0,missing=0,
                             active=True,trend="bull",volatility="low"), index=dates)
    from research import study_0120 as study
    for name in ["eligible","btc","q1","q2","q3","q4","q5"]:
        data[name] = 1.
    data["btc"] = range(len(data))
    periods = study.periods(data, data)
    periods.loc[periods.axis=="year","net"] = -1
    audit = study.decision(periods[periods.axis=="year"].assign(net=2.),
                           {k:(.001,2) for k in ["ic","spread","net"]},True)
    audit.update(action="specify")
    with pytest.raises(ValueError, match="2021"):
        verify.inference(data, periods, audit)
    periods.loc[periods.axis=="year","net"] = 2
    verify.inference(data, periods, audit)
    with pytest.raises(ValueError, match="decisión"):
        verify.inference(data, periods, audit | {"action":"archive"})


def test_data_control_detects_tampering_even_with_intact_manifest(tmp_path):
    import json
    raw = tmp_path/"bar.json"
    raw.write_bytes(b"[]")
    manifest = tmp_path/"sources.json"
    manifest.write_text(json.dumps({raw.name:{"sha256":verify.digest(raw),"bytes":2}}))
    assert verify.originals(manifest) == 1
    raw.write_bytes(b"{}")
    with pytest.raises(ValueError, match="bar.json"):
        verify.originals(manifest)


def test_correlations_are_pairwise_and_require_60_joint_days():
    series = pd.DataFrame({"a": range(61), "b":range(61,0,-1), "c":[None,None,*range(59)]})
    pairs = pd.DataFrame([dict(left="a",right="b",days=61,correlation=-1.)])
    verify.correlations(series,pairs)
    with pytest.raises(ValueError):
        verify.correlations(series,pairs.assign(days=59))
    with pytest.raises(ValueError):
        verify.correlations(series,pairs.assign(correlation=1.))


def test_unfilled_weight_stays_in_cash_and_does_not_distort_observed_ranks():
    scores = pd.DataFrame([range(21)], dtype=float)
    price = scores * 100
    price.loc[0,[10,20]] = float("nan")
    groups, ic, means, targets = verify.cross_section(scores,price)
    assert groups.loc[0,20] == 5 and groups.loc[0,16] == 4
    assert means[5].item() == pytest.approx(1350)
    assert means[1].item() == pytest.approx(150)
    assert ic.item() == pytest.approx(1)
    assert targets["momentum"].abs().sum(axis=1).item() == 4375
    assert targets["equal"].sum(axis=1).item() == pytest.approx(5000*19/21)
    assert targets["centered"].loc[0,19] == pytest.approx(5000*9/110)
    for weights in targets.values():
        assert weights.loc[0,[10,20]].eq(0).all()


def test_checker_flags_a_missing_intermediate_payment_but_accepts_frequency_changes():
    days = pd.to_datetime(["2023-05-10"], utc=True)
    slots = pd.to_datetime(["2023-05-10 00:00","2023-05-10 04:00","2023-05-10 08:00",
                            "2023-05-10 16:00","2023-05-10 20:00","2023-05-11 00:00"],utc=True)
    ticks = pd.DataFrame({"symbol":"A","slot":slots})
    assert verify.short_gaps(ticks) == {("A",days[0]+pd.Timedelta(hours=12))}
    assert not verify.short_gaps(ticks.iloc[[0,2,3,4,5]])
    assert not verify.short_gaps(ticks.iloc[[0,1,2,3,5]])


def test_unannounced_missing_next_open_stops_funding_before_midnight():
    day = pd.Timestamp("2022-07-01",tz="UTC")
    forced = pd.DataFrame({"A":[True],"B":[True],"C":[True],"D":[False]},index=[day])
    flows = pd.DataFrame({"date":day,"symbol":["A","A","B","C","D"]})
    slots = day+pd.Series(pd.to_timedelta([16,24,24,16,24],unit="h"))
    events = {"B":day+verify.ONE,"C":day+pd.Timedelta(hours=15)}
    assert verify.in_window(flows,slots,forced,events).tolist() == [True,False,True,False,True]
