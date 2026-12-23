"""Comprobación independiente del lanzador acotado y de sus identidades contables."""
from decimal import Decimal as D

import pytest

from qa import lab_history34 as qa
from quant_terminal.discovery.lab import engine, plan


def test_fixed_diagnostic_matrix_and_no_market_reads(monkeypatch):
    monkeypatch.setattr(qa.data,"historical",lambda *args:pytest.fail("El inventario de casos no consulta precios"))
    jobs=list(qa.cases())
    assert len(set(map(plan.key,jobs)))==len(jobs)==36
    assert all(j["rule"]["step"] in {15,60,240,1440} for j in jobs)
    assert {j["model"] for j in jobs if j["rule"]["step"]==1440}==set(engine.MODELS)


def test_independent_partial_payment_costs_and_leverage():
    # 2 unidades a 100, primera salida 1 a 105, segunda 1 a 110. Un pago de 1 % tras el parcial.
    trade = dict(qty="2",ref="100",fill="100.02",nominal="200.04",margin="40.008",leverage=5,
        entry=10,exit=40,risk="10",exits=[
            dict(at=20,qty="1",ref="105",fill="104.979",reason="parcial"),
            dict(at=40,qty="1",ref="110",fill="109.978",reason="objetivo")],
        payments=[dict(at=30,qty="1",rate=".01",mark="107",cash="-1.07")],
        gross="15",fees=".2074985",spread=".0415",slippage=".0415",funding="-1.07",penalty="0",
        net="13.6395015",r="1.36395015")
    assert qa.check_money(trade,60,False)==D("13.6395015")
    with pytest.raises(ArithmeticError):
        qa.check_money(trade|dict(fees=".21"),60,False)


@pytest.mark.parametrize("n",[0,3,14,18,28,29,34,35])
def test_reconstruction_checks_every_trade_and_never_uses_a_real_market(n,monkeypatch):
    monkeypatch.setattr(qa.data,"historical",lambda *args:pytest.fail("Mercado excluido"))
    job=list(qa.cases())[n]
    sim=engine.Simulator("synthetic")
    x=sim.run(job)
    verified=qa.verify(x,job,sim.start,sim.end)
    assert verified["base"]["count"]==len(x["trades"]) and "trades" not in verified
    assert verified["economic_sha"]==qa.digest({k:v for k,v in x.items() if k!="seconds"})
    x["adverse"]["payments"]+=1
    with pytest.raises(AssertionError):
        qa.verify(x,job,sim.start,sim.end)


def test_receipt_reconciles_charges_without_reopening_market(tmp_path,monkeypatch):
    monkeypatch.setattr(qa.data,"historical",lambda *args:pytest.fail("Mercado excluido"))
    jobs = list(qa.cases())[:1]
    monkeypatch.setattr(qa,"cases",lambda:iter(jobs))
    meta = dict(series=qa.digest(jobs),protocol=qa.study.PROTOCOL,manifest=qa.data.MANIFEST,
                consumed=2,budget=dict(storage=32))
    log = qa.Journal.create(tmp_path, meta)
    log.append("charge", ordinal=1, job=jobs[0], stage="inner", size=1)
    blank = dict(final=10000,count=0,payments=0,liquidation=0,gross_rate=0.,rate=0.)
    log.append("finished",key="i1",detail=dict(window=engine.boundaries("historical",False),
        spans=[],trades=[],adverse_trades=[],base=blank,adverse=blank,training=[],training_ok=True,
        edge=dict(fits_failed=0,fits_ok=0)))
    log.append("completed", fingerprint=log.result_hash, seconds=1, cpu=1)
    checked = qa.Journal.load(tmp_path,log.id,True)
    proof = qa.receipt(checked)
    assert proof["charges"]==3 and proof["rows"][0]["base"]["count"]==0
    checked.events[1]["stage"]="outer"
    with pytest.raises(AssertionError):
        qa.receipt(checked)
