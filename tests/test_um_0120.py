from decimal import Decimal

import pytest

from research import um_0120 as um


def test_historical_symbols_include_defunct_not_delivery_or_indices():
    assert um.contract("LUNAUSDT")
    assert um.contract("1000SHIBUSDT")
    for name in ("BTCUSDT_220624", "ETHBUSD", "BTCUSDC", "BTCDOMUSDT", "DEFIUSDT", "../BADUSDT"):
        assert not um.contract(name)


def test_archived_dot_index_is_kept_for_inventory_but_not_ranked():
    assert um.contract("DOTECOUSDT")
    assert not um.asset("DOTECOUSDT")
    assert not um.asset("BTCDOMUSDT")
    assert um.asset("DOTUSDT") and um.asset("LENDUSDT")


def test_bounded_kline_windows_and_funding():
    windows = list(um.windows())
    assert windows[0][0] == 1567296000000
    assert windows[-1][1] == 1735689600000
    assert windows[1][0] == windows[0][1]
    assert max(b - a for a, b in windows) <= 1000 * um.DAY
    for a, b in windows:
        assert f"endTime={b - 1}" in um.api("klines", a, b, "BTCUSDT")
    with pytest.raises(ValueError):
        um.api("fundingRate", um.START, um.END + 1)
    with pytest.raises(ValueError):
        um.api("klines", um.START, um.END, "BTCUSDT")


def test_funding_pagination_retains_symbols_at_tied_time():
    a = um.START
    def row(i, s):
        return dict(symbol=s, fundingTime=a + i, fundingRate="0.0001", markPrice="")
    first = [row(1, "AAAUSDT"), row(2, "BBBUSDT"), row(2, "CCCUSDT")]
    pages = {a: [row(0, "XXXUSDT"), *first[:2]], a+2: first[1:]}
    assert list(um.paginate(lambda t: pages[t], a, a + 3, limit=3)) == [
        row(0, "XXXUSDT"), *first]
    with pytest.raises(ValueError):
        list(um.paginate(lambda t: [row(0, "X")] * 3, a, a + 3, limit=3))


def test_local_cache_is_read_only_by_default_and_pinned(tmp_path):
    url = um.api("fundingRate", um.START, um.START+100)
    source = um.Cache(tmp_path, fetch=lambda _: b"[]")
    assert source.read("rates/a.json", url) == b"[]"
    source.seal()
    assert um.Cache(tmp_path).read("rates/a.json", url) == b"[]"
    (tmp_path / "rates/a.json").write_bytes(b"[1]")
    with pytest.raises(ValueError):
        um.Cache(tmp_path).read("rates/a.json", url)
    with pytest.raises(ValueError):
        um.Cache(tmp_path).read("rates/a.json", url+"0")
    with pytest.raises((ValueError, FileNotFoundError)):
        um.Cache(tmp_path).read("absent.json", url)


def test_daily_bar_checks_utc_flow_and_holdout():
    a = um.START
    bar = [a, "2", "3", "1", "2.5", "100", a+um.DAY-1, "240", 4, "50", "120", "0"]
    parsed = um.daily_bar(bar)
    assert parsed.close == Decimal("2.5") and parsed.quote_asset_volume == 240
    for index, value in ((6, a+1), (0, a+1), (2, "2.1"), (8, 0), (10, "241")):
        bad = bar.copy()
        bad[index] = value
        with pytest.raises(ValueError):
            um.daily_bar(bad)
    with pytest.raises(ValueError):
        um.daily_bar([um.END, *bar[1:6], um.END+um.DAY-1, *bar[7:]])


def test_vision_only_accepts_verified_pre_holdout_months():
    path = "data/futures/um/monthly/klines/LUNAUSDT/1d/LUNAUSDT-1d-2022-05.zip"
    def listing(*keys):
        return ("<ListBucketResult><IsTruncated>false</IsTruncated>"
                + "".join(f"<Contents><Key>{key}</Key></Contents>" for key in keys)
                + "</ListBucketResult>").encode()
    data = listing(path, path+".CHECKSUM")
    assert um.listed_months(data, "LUNAUSDT", 2022) == {"2022-05"}
    for symbol, year in [("LUNAUSDT", 2025), ("BTCUSDT", 2022), ("LUNAUSDT", 2023)]:
        with pytest.raises(ValueError):
            um.listed_months(data, symbol, year)
    with pytest.raises(ValueError):
        um.listed_months(listing(path), "LUNAUSDT", 2022)


def test_quarters_cover_every_day_exactly_once():
    q = list(um.quarters())
    assert q[0][0] == um.START and q[-1][1] == um.END
    assert all(b == c for (_, b), (c, _) in zip(q, q[1:]))
    assert sum(b-a for a,b in q) == 1949*um.DAY


def test_invalid_status_is_retained_not_confused_with_an_empty_list(tmp_path):
    cache = um.Cache(tmp_path, lambda _: b'{"code":-1122,"msg":"Invalid symbol status."}')
    assert not list(um.prices(cache, "GAIBUSDT"))
    assert len(cache.records) == 2
    other = um.Cache(tmp_path / "bad", lambda _: b'{"code":-1000}')
    with pytest.raises(ValueError):
        list(um.prices(other, "GAIBUSDT"))


def test_impossible_quote_volume_for_all_or_sell_side_is_rejected():
    a = um.START
    row = [a, "2", "3", "1", "2.5", "100", a+um.DAY-1, "240", 4, "50", "120", "0"]
    for idx, value in [(7, "301"), (10, "80")]:
        bad = row.copy()
        bad[idx] = value
        with pytest.raises(ValueError):
            um.daily_bar(bad)


def test_failed_download_does_not_poison_future_retries(tmp_path):
    cache = um.Cache(tmp_path, lambda _: b"")
    with pytest.raises(ValueError):
        cache.read("a.json", "example")
    assert not (tmp_path / "a.json").exists()


def test_minute_repair_requires_full_grid_and_does_not_change_prices():
    from research.recover_0120 import repaired

    def minute(i):
        t = um.START + 60000*i
        return [t, "2", "3", "1", "2.5", "100", t+59999, "240", 4, "50", "120", "0"]

    day = [um.START, "2", "3", "1", "2.5", "10", um.START+um.DAY-1, "345600",
           5760, "72000", "172800", "0"]
    series = [minute(i) for i in range(1440)]
    assert repaired(day, series).volume == 144000
    for altered in (series[1:], series[1:] + [series[-1]], series + [minute(1440)]):
        with pytest.raises(ValueError):
            repaired(day, altered)
    day[4] = "2.4"
    with pytest.raises(ValueError):
        repaired(day, series)


def test_archive_merge_retains_earlier_dead_and_relisted_history():
    from research.recover_0120 import join_bars

    def row(i, volume):
        t = um.START + um.DAY*i
        return [t, "2", "3", "1", "2.5", volume, t+um.DAY-1, 2*volume, int(volume>0), 0, 0, "0"]

    previous, now = row(0, 2), row(47, 3)
    assert list(join_bars([now], [previous])) == [previous, now]
    assert list(join_bars([row(0, 0), now], [previous])) == [previous, now]
    with pytest.raises(ValueError):
        list(join_bars([now], [previous, previous]))
    with pytest.raises(ValueError):
        list(join_bars([now], [row(47, 4)]))


def test_funding_missing_mark_is_not_a_zero_and_future_is_rejected():
    from research.recover_0120 import parse_payment

    row = {"symbol": "LUNAUSDT", "fundingRate": "-0.0001", "markPrice": "",
           "fundingTime": um.START + 6}
    assert parse_payment(row) == (um.START, um.START+6, Decimal("-0.0001"), None)
    for field, value in (("markPrice", "0"), ("fundingTime", um.END),
                         ("fundingTime", um.START+61000), ("fundingRate", "NaN")):
        with pytest.raises(ValueError):
            parse_payment(row | {field: value})


def test_bad_minute_is_rebuilt_from_actual_trades_or_rejected():
    from research.recover_0120 import from_trades

    a = um.START
    original = [a, "2", "3", "2", "3", "1", a+59999, "34", 2, "0", "0", "0"]
    ticks = [["id", "price", "qty", "quote_qty", "time", "is_buyer_maker"],
             ["1", "2", "5", "10", str(a+100), "true"],
             ["2", "3", "8", "24", str(a+59999), "false"],
             ["3", "5", "1", "5", str(a+60000), "false"]]
    repaired = from_trades(original, ticks)
    assert repaired[5] == 13 and repaired[7:11] == [34, 2, 8, 24]
    for bad in (ticks[:2], ticks+[ticks[1]], [ticks[0],ticks[1],ticks[1],ticks[2]]):
        with pytest.raises(ValueError):
            from_trades(original, bad)


def test_recovery_covers_partial_relisting_months():
    from research.recover_0120 import missing_prices

    day = um.START + 46*um.DAY
    rows = [[day, 2, 3, 1, 2, 1, day+um.DAY-1, 2, 1]]
    assert missing_prices(rows, {"2019-09", "2019-10"}) == ["2019-09", "2019-10"]


def test_settled_is_a_source_never_an_additional_asset():
    for name in ("ICPUSDT_SETTLED", "ICPUSDTSETTLED", "ICPUSDTSETTLEDSETTLED"):
        assert not um.contract(name)
        assert um.alias_base(name) == "ICPUSDT"
        assert f"symbol={name}&" in um.api("klines", *um.windows()[0], name)
    for name in ("ICPUSDT", "../ICPUSDTSETTLED", "BTCUSDT_210625"):
        assert um.alias_base(name) is None


def test_missing_funding_archive_remains_missing_and_does_not_trigger_404(tmp_path):
    from research.recover_0120 import supplement_funding

    def listing(url):
        assert "fundingRate/BTCUSDT/BTCUSDT-fundingRate-2019-" in url
        return b"<ListBucketResult><IsTruncated>false</IsTruncated></ListBucketResult>"

    cache = um.Cache(tmp_path, listing)
    bars = {um.START+i*um.DAY: type("Bar", (), {"volume": 1})() for i in range(2)}
    payments = {}
    assert supplement_funding(cache, "BTCUSDT", bars, payments) == 0
    assert not payments and len(cache.records) == 1
