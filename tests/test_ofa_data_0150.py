from pathlib import Path

import pytest

from research import ofa_data_0150 as src


def test_pinned_dates_and_external_cache():
    assert src.registration()
    assert not src.ROOT.is_relative_to(Path.cwd())
    assert len(src.DAYS)==92
    items=list(src.plan("minutes",[]))
    assert len(items)==15 and all(k=="1m" for s,d,k in items)
    assert len(src.catalog())>=920
    for day in ("2024-02-01","2025-01-01","2024-01-32"):
        with pytest.raises(ValueError):
            src.url("BTCUSDT",day,"trades")


def test_nominal_anomaly_requires_reconciliation_with_independent_bars():
    import pandas as pd
    from research.preflight_0150 import nominal_check
    from quant_backtest.microstructure import OHLCV
    traded=pd.DataFrame([{name:1 for name in OHLCV}])
    with pytest.raises(ValueError):
        nominal_check(traded,traded,traded.assign(quote=[3]))
    nominal_check(traded,traded,traded)


def test_zero_interest_creates_a_gap_and_no_return_over_the_gap():
    import pandas as pd
    from research.preflight_0150 import interest
    values=pd.Series([5,6,0,7,8])
    oi=interest([i*300000 for i in range(5)],values,values)
    assert pd.isna(oi.iloc[2].oi) and pd.isna(oi.iloc[3].oi_return)
    assert oi.iloc[4].oi_change==1


def test_quotes_are_restricted_to_assigned_windows():
    rows=[dict(symbol="BTCUSDT",day="2023-11-03",status="paired",control_day="2023-11-01"),
          dict(symbol="NEARUSDT",day="2023-11-05",status="overlap",control_day=None)]
    assert set(src.plan("quotes",rows))=={("BTCUSDT","2023-11-01","bookTicker"),
                                         ("BTCUSDT","2023-11-03","bookTicker")}
    assert not list(src.plan("quotes",[]))
