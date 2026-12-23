from decimal import Decimal as D

import numpy as np
import pandas as pd
import pytest

from quant_terminal.discovery.lab.account import Account
from quant_terminal.discovery.lab.data import MINUTE
from quant_terminal.discovery.lab.templates import make


def check(side="long", leverage=3, margin="isolated", hold=48, scenario="base", swing=None, assets=("BTC",), **params):
    rule = make("momentum", "swing", 60) | dict(hold=hold, atr_mult=1, risk_bp=25) | params
    account = Account(rule, dict(leverage=leverage, variable=False, margin=margin), scenario)
    idx = pd.date_range("2010-01-01", periods=120, freq="h", tz="UTC")
    start = int(idx[0].timestamp()*1000)
    f = pd.DataFrame(dict.fromkeys(["open", "high", "low", "mark_open", "mark_high", "mark_low"], 100.), index=idx)
    f["quote"] = 100020. if side == "long" else 100000.
    s = pd.DataFrame(dict(long=False, short=False, exit_long=False, exit_short=False, atr=2.,
                          trend="flat", volatility="normal"), index=idx)
    s.loc[idx[0], side] = True
    if swing:
        swing(f, s)
    payments = np.array([[start+i*60*MINUTE, .001, 100] for i in range(2, 68, 8)])
    account.segment(dict.fromkeys(assets, f), dict.fromkeys(assets, s), dict.fromkeys(assets, payments), 0, len(f))
    return account


@pytest.mark.parametrize("side,sign", [("long", 1), ("short", -1)])
@pytest.mark.parametrize("margin", ["cross", "isolated"])
@pytest.mark.parametrize("leverage", [1, 2, 3, 5, 10])
def test_funding_and_friction_are_not_leveraged(side, sign, margin, leverage):
    a = check(side, leverage, margin)
    t, = a.trades
    assert D(t["qty"]) == sign
    assert t["entry"]-t["signal"] == 3600000 and t["exit"]-t["entry"] == 48*3600000
    assert abs(D(t["margin"])*leverage-D(t["fill"])) < D("1e-22")
    assert D(t["gross"]) == 0 and D(t["fees"]) == D(".10")
    assert D(t["slippage"]) == D(t["spread"]) == D(".02")
    assert len(t["payments"]) == 6 and t["payments"][-1]["at"] == t["exit"]
    assert D(t["funding"]) == -sign*D(".60")
    assert a.cash == 10000-D(".14")-sign*D(".6")


def test_partial_exit_reduces_future_payments_and_shared_balance():
    def pulse(f, s):
        f.iloc[3, f.columns.get_loc("high")] = 103.
        f.iloc[4, f.columns.get_loc("open")] = 102.
    a = check(swing=pulse, assets=("ETH", "BTC"), partial=True)
    t, = a.trades
    assert t["asset"] == "BTC" and len(t["exits"]) == 2 and sum(a.veto.values()) == 1
    assert D(t["gross"]) == 1 and D(t["funding"]) == D("-.3")


def test_mark_liquidation_precedes_stop_only_when_collateral_fails():
    def shock(f, s):
        f.loc[f.index[2], ["mark_low", "low", "high"]] = [70, 80, 110]
    isolated = check(leverage=10, swing=shock)
    cross = check(leverage=10, margin="cross", swing=shock)
    assert isolated.trades[0]["reason"] == "liquidación" and isolated.frozen
    assert cross.trades[0]["reason"] == "stop" and cross.trades[0]["ambiguous"] == 1
    assert D(isolated.trades[0]["penalty"]) > 0


def test_expiry_cannot_cross_calendar_or_fill_same_open():
    assert not check(hold=118).trades
    assert check(scenario="delay").trades[0]["entry"]-check().trades[0]["entry"] == 3600000
    assert D(check(scenario="adverse").trades[0]["net"]) < D(check().trades[0]["net"])


def test_no_access_after_exit_and_delayed_invalidation():
    def invalidate(f, s):
        s.loc[s.index[3], "exit_long"] = True
        f.loc[f.index[5], "mark_low"] = 1.
    t, = check(leverage=10, swing=invalidate).trades
    assert t["reason"] == "invalidación" and t["exit"]-t["entry"] == 3*3600000
