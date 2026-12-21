import pytest
from quant_terminal.discovery.multi import contract as c, search
from quant_terminal.discovery.alpha.campaign import Charges
from quant_terminal.discovery.journal import Limit


def test_dense_account_chunks_are_ordered_and_checked(tmp_path):
    from quant_terminal.discovery.journal import Journal
    from quant_terminal.discovery.multi import campaign

    log = Journal.create(tmp_path,dict(budget=dict(storage=100)))
    job = dict(fold=0,rule={},stage="external",key="e0")
    trades = [dict(exit=i) for i in range(12001)]
    window = {s+"_detail":dict(trades=trades) for s in ("base","adverse","free","delay")}
    window["base"] = dict(count=len(trades))
    audit = job | dict(stage="audit",key="a0")
    campaign.commit(log,None,audit,dict(fold=0,rule={},details=[dict(base_detail=dict(trades=trades))]),{})
    campaign.commit(log,None,job,dict(fold=0,rule={},window=window),{})
    sealed = Journal.load(tmp_path,log.id,verify=True)
    assert len(sealed.detail("a0")["details"][0]["base_detail"]["chunks"])==7
    w = sealed.detail("e0")["window"]
    assert campaign.base_trades(sealed,w)==trades
    w["base_detail"]["chunks"]["e0-0-base-0"] = "wrong"
    with pytest.raises(ValueError):
        campaign.base_trades(sealed,w)


def test_ceiling_and_contract():
    for name in ("night","intensive"):
        spec = c.experiment(dict(source="asd05"),name)
        assert 0 < sum(c.batches(spec)) < 40000
        with pytest.raises(ValueError):
            c.experiment(spec | {"start": "2025"}, name)
    with pytest.raises(ValueError):
        c.experiment(dict(source="asd05"),"test")
    counter = Charges()
    for fold in range(3):
        counter.charge(fold,40000,80000)
        for a,p in ((1,0),(0,1)):
            with pytest.raises(Limit):
                counter.charge(fold,a,p)


def test_standalone_diagnostics_have_separate_progress_and_fingerprint(tmp_path):
    from quant_terminal.discovery.alpha.campaign import fingerprint
    from quant_terminal.discovery.journal import Journal
    from quant_terminal.discovery.multi import runtime

    spec = c.experiment(dict(source="calibration"),"test")
    budget = c.limits(dict(ram=20000,available=16000,free=24000,logical=8,physical=4),spec)
    assert budget["workers"]==1 and budget["trials"]==0
    log = Journal.create(tmp_path,dict(budget=budget,config=spec,parent=None))
    log.append("supplement_start",phase="supplement",usage=dict(seconds=3))
    log.append("supplement_done",key="extra-0",detail=dict(seed=1))
    before = fingerprint(log)
    log.append("aggregate",key="diagnostics",count=1)
    assert fingerprint(log)!=before
    status = runtime.snapshot(log)
    assert (status["supplement_done"],status["supplement_limit"],status["done"])==(1,17,0)


def test_net_is_absolute_and_cash_is_not_success():
    def score(net,stress):
        m = dict(net=net,drawdown=0,drawdown_capital=0,count=12,days=6,risk=False,
                 liquidations=0,indeterminate=0,insolvent=False,concentration=.3)
        return search.score([dict(base=m,adverse=m|dict(net=stress),info=dict(opportunities=100))]*3,1)
    assert not score(-.001,-.002)["eligible"]
    assert not score(.01,-.001)["eligible"]
    assert not score(0,0)["eligible"]
    assert score(.01,.005)["score"]==pytest.approx(49.9)
    assert score(.01,.005)["eligible"]
