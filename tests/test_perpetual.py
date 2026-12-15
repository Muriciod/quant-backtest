from datetime import UTC, datetime, timedelta
from decimal import Decimal as D

import pytest

from quant_backtest.execution import ExecutionCosts
from quant_backtest.perpetual import LinearPosition

T = datetime(2024, 1, 1, tzinfo=UTC)
H = timedelta(hours=1)


@pytest.mark.parametrize("side", [1, -1])
def test_linear_flows_and_mark(side):
    p = LinearPosition(T, 1000, side * 2, 100, ExecutionCosts())
    assert p.equity(105) == 1000 + side*10
    assert p.fund(T+H, D(".01"), 110) == -side*D("2.2")
    assert p.fund(T+2*H, D("-.005"), 90) == side*D(".9")
    assert p.equity(105) == 1000 + side*D("8.7")
    pnl = p.close(T+3*H, 110)
    assert pnl.gross == side*20 and pnl.net == side*D("18.7")


@pytest.mark.parametrize("side,entry,exit_,fees,net", [
    (1, 101, D("108.9"), D(".6376"), D("15.1624")),
    (-1, 99, D("111.1"), D(".6424"), D("-24.8424")),
])
def test_adverse_fills_fee_by_leg(side, entry, exit_, fees, net):
    p = LinearPosition(T, 1000, side*2, 100, ExecutionCosts(10, 20, 100))
    pnl = p.close(T+H, 110)
    assert (p.entry, pnl.exit, pnl.fees, pnl.net) == (entry, exit_, fees, net)
    assert pnl.slippage == D("4.2")
    assert pnl.net == pnl.gross + pnl.funding - pnl.fees - pnl.slippage


@pytest.mark.parametrize("qty", [0, -11, 11])
def test_exposure_limit(qty):
    with pytest.raises(ValueError):
        LinearPosition(T, 1000, qty, 100, ExecutionCosts())


def test_clock_and_short_revaluation():
    p = LinearPosition(T, 1000, -5, 100, ExecutionCosts())
    with pytest.raises(ValueError):
        p.check_exposure(160)
    with pytest.raises(ValueError):
        p.fund(T, D(".01"), 100)
    p.fund(T+H, D(".01"), 100)
    with pytest.raises(ValueError):
        p.fund(T+H, D(".01"), 100)
    with pytest.raises(ValueError):
        p.close(T+H, 100)
    p.close(T+2*H, 100)
    with pytest.raises(ValueError):
        p.fund(T+3*H, D(".01"), 100)

def test_short_gap_must_stop_the_study_before_settlement():
    p = LinearPosition(T, 10000, -25, 100, ExecutionCosts(5, 5, 2))
    with pytest.raises(ValueError):
        p.close(T+H, 600)
    assert not p.closed


def test_funding_cannot_exceed_available_equity():
    p = LinearPosition(T, 1000, 9, 100, ExecutionCosts())
    with pytest.raises(ValueError):
        p.fund(T+H, D(".2"), 100)
    assert p.funding == 0
