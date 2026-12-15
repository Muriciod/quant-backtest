import pandas as pd
import pytest

from research.verify_0150 import check_tail


def test_replica_detects_changed_preflight_even_with_same_count(tmp_path):
    from research.verify_0120 import replica
    from research.ofa_0150 import match
    from quant_backtest.reporting import _write_json
    rows = [dict(symbol="ETHUSDT",day="2024-01-04",minute=m,side="short",near=True,
                 confirmed=True,role=k,extreme=k=="pressure")
            for m,k in [(125,"neutral"),(180,"pressure"),(190,"pressure")]]
    a,b,c = [tmp_path/k for k in ("a","b","c")]
    for path,order in [(a,rows),(b,rows[::-1]),(c,[rows[0]|dict(minute=120),*rows[1:]])]:
        path.mkdir()
        _write_json(path/"signals.json",match(order))
    assert replica(a,b)==1
    with pytest.raises(ValueError,match="réplica diferente"):
        replica(a,c)


def test_audit_uses_maker_side_includes_boundary_and_detects_wrong_qty():
    r = dict(side="long",low="100",high="104",quarter_buy="0.1",quarter_sell="0.3",extreme=True)
    trades = pd.DataFrame(dict(price=[100,101,101.01],qty=[.1,.3,9],
                               is_buyer_maker=[False,True,False]))
    assert check_tail(trades,r)
    with pytest.raises(ValueError,match="cuarto"):
        check_tail(trades,r|dict(quarter_sell="0.2"))
