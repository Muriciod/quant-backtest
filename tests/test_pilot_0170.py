import gzip
import hashlib

import pytest

from research import pilot_0170 as pilot

START = 1717200000000000
SYMBOL = "BTCUSDT"


def fixture(root, kind, rows):
    path = root / f"{SYMBOL}-{kind}.part"
    body = [pilot.HEADERS[kind]]
    for t, fields in rows:
        body.append(f"binance-futures,{SYMBOL},{START+t-500},{START+t},{fields}")
    payload = gzip.compress(("\n".join(body)+"\n").encode(), mtime=0)[:-8]
    path.write_bytes(payload)
    return hashlib.sha256(payload).hexdigest()


def miniature(root):
    end = 3_000_001
    feeds = {
        "incremental_book_L2": [(1000,"true,bid,99,2"), (1000,"true,bid,99.99,2"),
                                (1000,"true,ask,100.01,1"), (1000,"true,ask,101,1"),
                                (1000001,"false,bid,99.99,5"), (end,"false,bid,99.99,7")],
        "quotes": [(1000,"1,100.01,99.99,2"), (1000001,"1,100.01,99.99,5"),
                   (end,"1,100.01,99.99,7")],
        "trades": [(1000000,"300,buy,100.01,3"),(1000001,"301,sell,99.99,2"),
                   (end,"302,sell,99.99,10")],
        "derivative_ticker": [(1000,",,,,,,100"),(end,",,,,,,101")],
    }
    return {k: fixture(root,k,v) for k,v in feeds.items()}


def test_no_future_quote_trade_or_partial_batch_in_cut(tmp_path):
    hashes = miniature(tmp_path)
    rows, report = pilot.session(tmp_path, SYMBOL, hashes, seconds=3)
    assert report["matched"] == 2
    assert rows[0]["book"]["depth"][1] == [2,1]
    assert rows[1]["book"]["depth"][1] == [5,1]
    assert rows[0]["prints"] == [[100.01,3,0]]
    assert [r["cvd"] for r in rows] == [3,1,1]
    assert rows[2]["prints"] == []
    data = {SYMBOL: rows}
    html = pilot.panel(data)
    assert html == pilot.panel({SYMBOL: pilot.session(tmp_path, SYMBOL, hashes, seconds=3)[0]})
    assert "__DATA__" not in html and '"cvd":3' in html


def test_quotes_audit_catches_wrong_size(tmp_path):
    hashes = miniature(tmp_path)
    hashes["quotes"] = fixture(tmp_path, "quotes", [
        (1000,"1,100.01,99.99,3"),(3000001,"1,100.01,99.99,7")])
    with pytest.raises(ValueError, match="BBO"):
        pilot.session(tmp_path, SYMBOL, hashes, seconds=3)


def test_missing_quote_on_size_change(tmp_path):
    hashes = miniature(tmp_path)
    hashes["quotes"] = fixture(tmp_path, "quotes", [
        (1000,"1,100.01,99.99,2"),(3000001,"1,100.01,99.99,7")])
    with pytest.raises(ValueError, match="BBO"):
        pilot.session(tmp_path, SYMBOL, hashes, seconds=3)


@pytest.mark.parametrize("rows", [
    [(1,"1,buy,5,2")],
    [(2,"1,buy,5,2"),(1,"2,sell,5,2"),(3000001,"3,buy,5,2")],
    [(1,"1,buy,5,2"),(2,"3,sell,5,2"),(3000001,"4,buy,5,2")],
    [(1,"1,buy,5,-1"),(3000001,"2,buy,5,2")],
    [(1,"1,buy,5,2"),(16000000000000,"2,buy,5,2")],
])
def test_reject_short_prefix_bad_flow_or_clock(tmp_path, rows):
    hashes = miniature(tmp_path)
    hashes["trades"] = fixture(tmp_path, "trades", rows)
    with pytest.raises(ValueError):
        pilot.session(tmp_path, SYMBOL, hashes, seconds=3)


def test_reject_modified_prefix(tmp_path):
    hashes = miniature(tmp_path)
    hashes["quotes"] = "0"*64
    with pytest.raises(ValueError, match="SHA"):
        pilot.session(tmp_path, SYMBOL, hashes, seconds=3)


def test_data_not_in_repo_or_onedrive(tmp_path):
    with pytest.raises(ValueError):
        pilot.external(pilot.ROOT / "results")
    with pytest.raises(ValueError):
        pilot.external(tmp_path / "OneDrive - Empresa" / "libro")
