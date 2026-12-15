import numpy as np
import pandas as pd
import pytest
from research import study_0130 as lab


def test_calendar_excludes_tails_and_reserve():
    assert len(lab.DATES)==731 and lab.DATES[-1].year==2024


def test_joint_months_preserve_cross_asset_dependency():
    a=pd.Series(np.arange(730)/1e6,index=lab.DATES[:-1])
    assert lab.interval(a,-a)==(0.,0.)
    with pytest.raises(ValueError):
        lab.interval(a,a.iloc[:-1])


def test_capital_denominator_opportunity_and_drawdown():
    x=lab.ratios(np.array([.1,-.1]))
    assert x["sortino"]==pytest.approx(0.)
    assert x["sharpe"]==pytest.approx(0.)
    assert lab.ratios(np.zeros(730))==dict(sharpe=None,sortino=None)


def test_decision_rejects_single_winner_and_requires_real_marks():
    sample=pd.DataFrame({"symbol":["BTCUSDT","ETHUSDT"],"cagr":[.10,.04],"net":[.21,.081],
      "min_year":[.02,.02],"without_best":[.08,.03],"marked_pnl":[30.,3.],"breaches":[0,0],
      "failed":[0,0],"cost2":[.1,.01],"half":[.07,.01]})
    assert lab.decision(sample,.001)=="A"
    assert lab.decision(sample,0.)=="B"
    for key in ("min_year","without_best","marked_pnl","cost2","half"):
        assert lab.decision(sample.assign(**{key:[.01,0.]}),.01)=="B"
    assert lab.decision(sample.assign(net=[-.01,-.1]),-.002)=="C"
    assert lab.decision(sample.iloc[:1],.001)=="B"


def test_independent_reconciliation_rejects_an_incorrect_payment():
    from research.verify_0130 import check
    check([1.25,-1.25],[1.25,-1.25],"funding")
    with pytest.raises(ValueError,match="funding"):
        check([1.25,-1.25],[-1.25,1.25],"funding")


def test_reproducible_emission(tmp_path):
    for name in ("a","b"):
        with lab.compressed(tmp_path/name,["test"]) as emit:
            emit([1])
    assert (tmp_path/"a").read_bytes()==(tmp_path/"b").read_bytes()


def test_stress_chart_distinguishes_rejections_and_breaches():
    from research.charts_0130 import stress
    from xml.etree import ElementTree
    chart=stress(pd.DataFrame(dict(mode=["base","base","lag"],status=["deficit","rejected","closed"],
                                   net_return=[.001,0.,-.001])))
    svg=ElementTree.fromstring(chart)
    assert len(svg.findall(".//{*}circle"))==2


def test_avoid_overwrite(tmp_path):
    with pytest.raises(FileExistsError):
        lab.run(tmp_path)
