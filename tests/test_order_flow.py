from datetime import UTC, datetime, timedelta
from decimal import Decimal as D

import pytest

from quant_backtest.data import load_market, parse_candle
from quant_backtest.order_flow import measure
from quant_backtest.binance_vision import Archive
from test_historical import FakeVision, day, series


def candle(i=0, fields=("1000","10","2","200"), volume="10"):
    return parse_candle(datetime(2020,1,1,tzinfo=UTC) + i*timedelta(minutes=15),
                        ("100","102","99","101",volume,*fields))


def test_extra_fields_and_old_csv(tmp_path):
    p = tmp_path/"bars.csv"
    prefix = "Timestamp,Open,High,Low,Close,Volume"
    extra = ",quote_asset_volume,number_of_trades,taker_buy_base_asset_volume,taker_buy_quote_asset_volume"
    row = "2020-01-01T00:00:00Z,100,102,99,101,10"
    p.write_text(prefix+extra+"\n"+row+",1000,10,2,200\n")
    assert load_market(p,"BTC/USDT","15m").candles == (candle(),)
    p.write_text(prefix+"\n"+row+"\n")
    old = load_market(p,"BTC/USDT","15m").candles[0]
    assert old.volume == 10 and old.number_of_trades is None
    with pytest.raises(ValueError):
        list(measure([old]))


@pytest.mark.parametrize("fields", [("1000","10","11","200"), ("1000","10","2","1001"),
                                    ("1000","2.2","2","200"), ("1000","0","2","200"),
                                    ("1000","10","-1","200"), ("NaN","2","2","200")])
def test_bad_fields(fields):
    with pytest.raises(ValueError):
        candle(fields=fields)


def test_original_slots_from_zip():
    a = Archive("BTCUSDT","15m",day("2020-01-01"),"monthly")
    api = FakeVision()
    api.add(a,series("2020-01-01","2020-01-02",units=1000,step=timedelta(minutes=15)))
    ts, fields = next(a.rows(api(a.url), a.start,a.end,include_flow=True))
    assert len(next(a.rows(api(a.url), a.start,a.end))[1]) == 5
    bar = parse_candle(ts, fields)
    assert (bar.quote_asset_volume,bar.number_of_trades,bar.taker_buy_base_asset_volume,
            bar.taker_buy_quote_asset_volume)==(300,1,1,100)


def test_flow_prefix_and_zero_volume():
    bars = [candle(),candle(1),candle(2,("2000","1","17","1700"),"20")]
    zero = candle(3,("0","0","0","0"),"0")
    rows = list(measure(bars+[zero],lookback=2))
    assert rows[:3] == list(measure(bars, lookback=2))
    assert rows[0].buy==2 and rows[0].sell==8 and rows[0].delta==-6
    assert rows[0].imbalance == D("-.6") and rows[0].displacement == D(".01")
    assert rows[1].relative_volume is None
    assert rows[2].relative_volume == 2 and rows[2].cvd==2
    assert rows[3].imbalance is None and rows[3].cvd==2
    assert rows[3].relative_volume==0
    with pytest.raises(ValueError):
        list(measure(bars[::2]))


def test_reservation_and_undefined_relative_volume():
    from dataclasses import replace
    zeros = [candle(i,("0","0","0","0"),"0") for i in range(2)]
    assert list(measure(zeros+[candle(2)],2))[-1].relative_volume is None
    with pytest.raises(ValueError, match="2025"):
        list(measure([replace(candle(),timestamp=datetime(2025,1,1,tzinfo=UTC))]))


def test_flow_archive_cutoff_before_disk(monkeypatch):
    from pathlib import Path
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1]/"research"))
    from audit_050 import read_archive
    with pytest.raises(ValueError,match="fuera"):
        read_archive(Archive("ETHUSDT","15m",day("2025-01-01"),"monthly"))
