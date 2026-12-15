import numpy as np
import pytest

from quant_backtest.data import MarketData
from quant_backtest.execution import ExecutionCosts
from quant_backtest.exit_management import protect_profit
from test_exit_090 import START, STEP, run


def test_control_caliper_and_history():
    from research.study_090 import choose_control
    candidates = [1, 97, 193, 289, 385]
    vol = np.ones(500)
    vol[289] = .5
    vol[193] = 1.02
    vol[97] = 1.05
    used = {1}
    assert choose_control(385,candidates,vol,used) == 193
    assert choose_control(385,candidates,vol,used|{193}) == 97
    assert choose_control(97,candidates,vol,used) is None


def test_forward_return_and_common_window():
    from research.study_090 import paths
    prices = np.array([[100,101,99,100]]*34,dtype=float)
    prices[3] = [100,112,95,110]
    got = list(paths(prices,2,ExecutionCosts()))
    assert got[0]["gross_bp"] == pytest.approx(1000)
    assert got[0]["mfe_bp"] == pytest.approx(1200)
    assert got[0]["mae_bp"] == pytest.approx(500)
    assert got[-1]["minutes"] == 480 and got[-1]["gross_bp"] == 0
    assert not list(paths(prices,3,ExecutionCosts()))


def test_exit_replay_and_reproducibility():
    from quant_backtest.data import Candle
    from research.study_090 import replay
    from decimal import Decimal as D
    rows = [(100,101,99,100),(100,106,98,105),(106,109,104,108),(107,110,103,104)]
    bars = tuple(Candle(START+i*STEP,D(o),D(h),D(l),D(c),D(1)) for i,(o,h,l,c) in enumerate(rows))
    market = MarketData("X",STEP,bars,"")
    original = run(rows[1:],None)
    first = replay(market,original,ExecutionCosts(),protect_profit)
    assert first == replay(market,original,ExecutionCosts(),protect_profit)
    assert first.trades[0].entry.risk == original.trades[0].entry.risk
    assert first.trades[0].exit.reason == "profit_stop"
    assert first.equity[-1].equity == D("10021.25")


def test_structure_exit_uses_confirmed_direction_of_received_bar():
    from types import SimpleNamespace
    from quant_backtest.context import Levels
    from research.study_090 import choose_exit
    point_at = {START:SimpleNamespace(structure=Levels(direction=1)),
                START+STEP:SimpleNamespace(structure=Levels(direction=-1))}
    manager = choose_exit("structure",point_at)
    assert manager(SimpleNamespace(timestamp=START),None,ExecutionCosts()) is None
    assert manager(SimpleNamespace(timestamp=START+STEP),None,ExecutionCosts()).close
