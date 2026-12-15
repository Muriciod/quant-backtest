from decimal import Decimal as D

import pytest

from quant_backtest.l2 import Book

S = 1_000_000
SNAP = [("bid", "99.70", "1"), ("bid", "99.91", "2"), ("bid", "99.99", "2"),
        ("ask", "100.01", "1"), ("ask", "100.30", "5")]


def apply(book, t, changes=SNAP, snapshot=True, exchange=None):
    book.apply(t, exchange if exchange is not None else t-50, snapshot,
               [(s, D(p), D(q)) for s, p, q in changes])


def test_snapshot_deletes_and_absolute_replacement():
    book = Book()
    apply(book, S, [("ask","101","3")], False)
    assert book.top() is None
    apply(book, S+1)
    apply(book, S+2, [("bid","99.99","0"), ("bid","99.91","1"), ("ask","102","0")], False)
    assert book.top() == (D("99.91"), 1, D("100.01"), 1)
    apply(book, S+3, [("bid","88","1"), ("ask","90","2")])
    assert book.top() == (88, 1, 90, 2)
    assert book.stats["snapshots"] == 2


def test_atomic_update_and_exchange_clock_does_not_reorder_receipts():
    b = Book()
    apply(b, S)
    apply(b, S+1, [("bid","100.02","1"), ("ask","100.01","0")], False, S-200)
    assert b.top() == (D("100.02"), 1, D("100.30"), 5)
    assert b.sample(S+1, D(".1"))["exchange"] == S-200
    with pytest.raises(ValueError):
        apply(b, S)


@pytest.mark.parametrize("change", [
    ("bid","100.01","1"), ("bid","101","1"), ("ask","100.01","0")
])
def test_crossed_locked_or_empty_loses_sync_until_snapshot(change):
    b = Book()
    apply(b, S, SNAP[:-1])
    apply(b, S+1, [change], False)
    assert b.top() is None
    apply(b, S+2, [("ask","101","1")], False)
    assert b.sample(2*S, D(".1")) is None
    apply(b, 3*S)
    assert b.top() is not None


@pytest.mark.parametrize("change", [
    ("bid","1","-1"), ("bad","1","2"), ("ask","NaN","1"),
    ("ask","0","1"), ("ask","100","Infinity")
])
def test_reject_invalid_update(change):
    b = Book()
    apply(b, S)
    with pytest.raises(ValueError):
        apply(b, S+1, [change], False)


def test_gap_not_carried_or_repaired_by_deltas():
    b = Book()
    apply(b, S)
    assert b.sample(3*S, D(".1"))
    assert b.sample(4*S, D(".1")) is None
    apply(b, 4*S+1, SNAP, False)
    assert b.top() is None
    apply(b, 5*S)
    assert b.sample(5*S, D(".1"))["change"] is None


def test_depth_spread_heatmap_and_persistent_peak():
    b = Book()
    for t in range(1, 6):
        apply(b, t*S, SNAP, t == 1)
        r = b.sample(t*S, D(".1"))
        if t < 5:
            assert r["signal"] is None
    assert r["depth"] == [[2,1],[4,1],[4,1]]
    assert r["ratio"] == 4 and r["obi"] == r["signal"] == .6
    assert r["spread"] == 2 and r["mid"] == 100
    assert r["peaks"] == [[99.99,2,1,5],[100.01,1,1,5]]
    assert r["heat"] == [[99.9,4,0],[100,0,1]]
    apply(b, 6*S, [("bid","99.91","3")], False)
    r = b.sample(6*S, D(".1"))
    assert r["change"] == [1,0] and r["peaks"][0] == [99.91,3,9,1]
    assert r["signal"] == pytest.approx((2.4+2/3)/5)
    apply(b, 7*S)
    r = b.sample(7*S, D(".1"))
    assert r["peaks"][0][-1] == 1 and r["signal"] is r["change"] is None
    assert r["restart"]


def test_heat_splits_sides_in_same_cell_and_caps_snapshot_range():
    b = Book(snapshot_limit=2)
    apply(b, S, SNAP + [("ask","100.04","2")])
    row = b.sample(S, D("3"))
    assert row["heat"] == [[99,4,3]]
    assert row["depth"] == [[2,None],[None,None],[None,None]]
    apply(b, 2*S, [("bid","99.99","0")], False)
    row = b.sample(2*S, D("3"))
    assert not row["restart"]
    assert row["heat"] == [[99,2,3]]


def test_unknown_depth_is_not_zero_and_missed_seconds_break_streak():
    b = Book()
    apply(b, S, SNAP[1:])
    r = b.sample(S, D(".1"))
    assert r["depth"] == [[2,1],[None,1],[None,1]]
    assert r["obi"] is r["ratio"] is None
    r = b.sample(3*S, D(".1"))
    assert r["peaks"] == [None,[100.01,1,1,1]]
    with pytest.raises(ValueError):
        b.sample(S, D(".1"))


def test_outside_snapshot_keep_top_but_suppress_both_sides_of_depth():
    b = Book()
    apply(b, S, SNAP[:-1])
    apply(b, S+1, [("ask","100.01","0"), ("ask","100.02","3")], False)
    row = b.sample(2*S, D(".1"))
    assert row["ask"] == 100.02
    assert row["heat"] == [] and row["depth"] == [[None,None]]*3
    assert row["peaks"] == [None,None]
