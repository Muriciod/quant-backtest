from decimal import Decimal

import pytest

from quant_backtest.data import load_market


FIRST = "2024-01-01T00:00:00Z,100,101,99,100.123456789,0"
SECOND = "2024-01-01T04:00:00+03:00,120,125,110,122,5"


def test_load_normalizes_to_utc_and_keeps_exact_prices(write_market):
    market = load_market(write_market([FIRST, SECOND]), "ETH/USDT", "1h")
    assert market.symbol == "ETH/USDT"
    assert market.interval.total_seconds() == 3600
    assert market.candles[0].close == Decimal("100.123456789")
    assert market.candles[1].timestamp.isoformat() == "2024-01-01T01:00:00+00:00"


@pytest.mark.parametrize(("second", "message"), [
    ("2023-12-31T21:00:00-03:00,100,101,99,100,1", "duplicado"),
    ("2023-12-31T23:00:00Z,100,101,99,100,1", "cronológico"),
    ("2024-01-01T02:00:00Z,100,101,99,100,1", "intervalo"),
    ("2024-01-01T01:00:00,100,101,99,100,1", "zona"),
    ("2024-01-01T01:00:00+00:60,100,101,99,100,1", "zona"),
    ("2024-01-01T01:00:00Z,,101,99,100,1", "open"),
    ("2024-01-01T01:00:00Z,1_00,101,99,100,1", "open"),
    ("2024-01-01T01:00:00Z,100,99,98,100,1", "OHLC"),
    ("2024-01-01T01:00:00Z,100,101,98,100,-1", "volume"),
    ("2024-01-01T01:00:00Z,100,101,98,100,NaN", "volume"),
    ("2024-01-01T01:00:00Z,100,101,98,100,1,extra", "columnas"),
    ("2024-01-01T01:00:00Z,100,101,98,100", "columnas"),
    ("", "columnas"),
])
def test_invalid_rows_fail_at_source(write_market, second, message):
    with pytest.raises(ValueError, match=f"fila 3.*{message}"):
        load_market(write_market([FIRST, second]), "BTC/USDT", "1h")


@pytest.mark.parametrize("header", [
    "Timestamp,Open,High,Low,Close,Close", "Timestamp,Open,High,Low,Close",
    "Timestamp,Open,High,Low,Close,Volume,Unexpected", "",
])
def test_invalid_headers_fail(tmp_path, header):
    path = tmp_path / "bad.csv"
    path.write_text(header + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="encabezado"):
        load_market(path, "BTC/USDT", "1h")


def test_csv_requires_at_least_one_bar(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("Timestamp,Open,High,Low,Close,Volume\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no contiene velas"):
        load_market(path, "BTC/USDT", "1h")


@pytest.mark.parametrize("interval", ["0h", "1M", "1.5h", "-1d", "hour"])
def test_rejects_unsupported_intervals(write_market, interval):
    with pytest.raises(ValueError, match="intervalo"):
        load_market(write_market([FIRST]), "BTC/USDT", interval)
