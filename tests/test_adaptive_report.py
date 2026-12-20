"""La explicación mira barras cerradas y los CSV preservan contabilidad exacta."""
from decimal import Decimal
from io import BytesIO
from zipfile import ZipFile

import pytest

from quant_terminal.discovery.adaptive import campaign, contract, panel, report, search
from quant_terminal.discovery.journal import Journal
from quant_terminal.discovery.workers import initialize


@pytest.fixture(scope="module")
def sample():
    initialize()
    spec = contract.experiment({"source":"fictitious"})
    data = panel.assemble(spec,panel.synthetic(spec))
    a,b = contract.windows("demo",0)[0]
    cut = data.prefix(b)
    control = search.benchmarks(cut,(a,b))
    rules = [next(r for r in search.GRID if r["step"]==step and r["family"]=="continuation"
                  and r["model"]=="rule" and r["exit"]=="atr")|{"ordinal":step} for step in (1,4)]
    source = campaign._inputs(cut,(a,b))
    return [(r,search._evaluate(cut,0,(a,b),r,search.control_metrics(control),False)|{"inputs":source})
            for r in rules]


@pytest.mark.parametrize("n",[0,1])
def test_decision_timestamps_inputs_and_ohlc_excursions(sample,n):
    r,w = sample[n]
    trade = w["trades"][0]
    i = trade["decision"]
    view = report.explain(w,r,i)
    step = r["step"]
    assert "trade" not in view and "outcome" not in view
    assert len(view["chart"])==24 and view["chart"][-1][0]==view["signal"]==trade["signal"]
    assert view["signal"]==w["curve"][0][0]+(i//5+1)*step*3600
    assert view["signal"]+3600==trade["entry"]
    assert set(view["features"])==set(r["columns"])|{"atr"}
    assert view["features"]["log1"]==w["inputs"]["features"][f'{step}-12']["log1"][i//5][i%5]
    visible = report.explain(w,r,i,True)
    assert visible["trade"]==trade and visible["chart"][-1][0]==trade["exit"]
    assert visible["chart"][24][1]==float(trade["entry_ref"])
    assert visible["outcome"]["mfe_bp"]>=0>=visible["outcome"]["mae_bp"]
    assert visible["outcome"]["hours"]==(trade["exit"]-trade["entry"])//3600
    assert report.listed(w,r,kind="trade")["total"]==len(w["trades"])
    assert report.listed(w,r,kind="trade")["items"][0]["signal"]==trade["signal"]
    with pytest.raises(ValueError):
        report.listed(w,r,kind="win")


def test_hidden_outcome_ignores_future_and_includes_abstention(sample):
    r,w = sample[1]
    index = next(i for i,v in enumerate(w["decisions"]) if type(v) is str)
    hidden = report.explain(w,r,index)
    inputs = w["inputs"] | dict(open=[["25"]*len(v) for v in w["inputs"]["open"]])
    modified = w | dict(inputs=inputs,trades=[],metrics={})
    assert hidden==report.explain(modified,r,index)
    assert report.explain(w,r,index,True)["trade"] is None
    for bad in (-1,True,len(w["decisions"])):
        with pytest.raises(ValueError):
            report.explain(w,r,bad)
    with pytest.raises(ValueError):
        report.explain(w,r,index,"yes")


def test_no_partial_adaptive_archive_even_if_generic_writer_called(tmp_path):
    log = Journal.create(tmp_path,dict(config=contract.experiment({"source":"fictitious"}),budget={"storage":16}))
    with pytest.raises(ValueError):
        log.export()


def test_export_csv_exact_trade_cash_flows_and_reason(sample):
    r,w = sample[0]
    import csv
    saved = BytesIO()
    with ZipFile(saved,"w") as archive:
        report.trades_csv(archive,"i0-1",dict(windows=[w]))
    with ZipFile(saved) as z:
        rows = list(csv.DictReader(z.read("trades/i0-1.csv").decode("utf-8-sig").splitlines()))
    assert len(rows)==len(w["trades"])
    for row,t in zip(rows,w["trades"],strict=True):
        assert row["net_usdt"]==t["net"] and row["reason"]==t["reason"]
        assert Decimal(row["qty"])==Decimal(t["qty"])
        assert row["risk_usdt"]==t["risk_usdt"]


def test_overlapping_filter_denominators_and_nonselected_do_not_gain_exteriors():
    base = dict(rule=dict(family="context",step=1,number=88,exit="atr"),fold=0,stage="internal",
                eligible=False,pruned=True,reasons=[[0,"","risk"],[0,"","days"],[0,"","count"]],
                score=None,metrics=dict(gross=.03,net=-.02),periods=1)
    other = base | dict(eligible=True,pruned=False,reasons=[],score=7,periods=3)
    report_data = report.statistics([base,other|dict(fold=1),other|dict(fold=2)],[None,None,88])
    assert report_data["reasons"]==dict(days=1,risk=1,count=1,outscored=1)
    assert report_data["first"]==dict(risk=1,outscored=1)
    assert report_data["funnel"]==[3,2,2,1]
    assert report_data["families"]=={"context":3}
    assert report_data["clocks"]=={"1":3}
    assert report_data["scores"]==[7,7]


def test_export_verification_detects_changed_controls_and_filtered_chain():
    from hashlib import sha256
    import json
    from qa.audit_night import verify_export

    event = {"seq":1,"kind":"created"}
    header = sha256(b'["demo",{"kind":"created","seq":1}]').hexdigest()
    for fault in (None,"detail","chain"):
        saved = BytesIO()
        chain = header if fault!="chain" else "0"*64
        contents = {"report.json":b'{"id":"demo"}',"detail/b0-0.json":b"{}",
                    "audit.json":json.dumps(dict(events=[event],export_chain=chain)).encode()}
        with ZipFile(saved,"w") as z:
            z.writestr("SHA256SUMS","".join(f"{sha256(v).hexdigest()}  {k}\n" for k,v in contents.items()))
            if fault=="detail":
                contents["detail/b0-0.json"] = b'{"modificado":true}'
            for k,v in contents.items():
                z.writestr(k,v)
        with ZipFile(saved) as z:
            if fault:
                with pytest.raises(AssertionError):
                    verify_export(z)
            else:
                verify_export(z)
