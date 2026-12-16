import csv
import json
import sqlite3
from dataclasses import replace
from decimal import Decimal as D

import pytest

from quant_terminal.agent.analytics import PerformanceAnalytics
from quant_terminal.agent.execution import Settings
from quant_terminal.agent.journal import TradeJournal
from quant_terminal.agent.market import ASSETS, MarketDataProvider, MINUTE, ms
from quant_terminal.agent.models import Proposal
from quant_terminal.agent.session import Session


@pytest.fixture
def journal(tmp_path):
    db = TradeJournal(tmp_path)
    yield db
    db.close()


def start(db, **params):
    return Session(db, Settings.parse(params))


def events(frames, action=None):
    return [e for frame in frames for e in frame["events"] if not action or e["action"] == action]


def test_wait_can_stay_active_without_orders_or_fake_opportunities(journal):
    s = start(journal, scenario="quiet")
    frames = [s.step() for _ in range(48)]
    assert all(e["action"] == "WAIT" for e in events(frames))
    assert len(events(frames)) == 48*5
    snap = s.stop()
    assert snap["account"]["equity"] == 10000 and snap["account"]["closed"] == 0
    assert snap["stats"]["expectancy"] is None and snap["stats"]["win_rate"] is None
    assert snap["stats"]["profit_factor"] is None
    assert not snap["positions"] and snap["state"] == "stopped"
    assert journal.verify(s.id)["frames"] == 50


@pytest.mark.parametrize("model", ["rules", "logistic"])
def test_fixed_seed_reproduces_all_market_actions_and_loss_trades(journal, model):
    a = start(journal, seed=713, scenario="volatile", model=model)
    b = start(journal, seed=713, scenario="volatile", model=model)
    assert a.id != b.id
    for _ in range(90):
        x, y = a.step(), b.step()
        assert x["contexts"] == y["contexts"] and x["events"] == y["events"]
        assert x["positions"] == y["positions"] and x["account"] == y["account"]
    last = a.stop()
    b.stop()
    trades = [t for f in journal.records(a.id) for t in f["trades"]]
    assert len(trades) == last["account"]["closed"] == len(set(t["id"] for t in trades)) > 0
    assert any(t["net"] < 0 for t in trades)
    assert abs(sum(t["net"] for t in trades)-last["account"]["realized"]) < D("1e-20")
    assert not last["positions"] and len(journal.sessions()) == 2
    assert last["stats"]["loss_streak"] >= 1
    assert sum(last["stats"]["distribution"]) == len(trades)
    assert sum(v["count"] for v in last["stats"]["by_asset"].values()) == len(trades)


def test_orders_try_once_at_a_later_open_and_keep_signal_context(journal):
    s = start(journal, latency=2, duration=3)
    first = s.step()
    frames = [first] + [s.step() for _ in range(64)]
    fills = [e for e in events(frames) if e["phase"] == "fill"]
    assert fills and len({e["trade"] for e in fills}) == len(fills)
    for fill in fills:
        source = journal.read(s.id, fill["signal"])
        assert fill["time"] == source["time"]+120000
        assert fill["seq"] == source["seq"]+3
        assert any(x.get("trade") == fill["trade"] for x in source["events"])
        detail = journal.detail(s.id, fill["seq"], fill["index"])
        assert detail["context"]["time"] == source["time"]
        assert all(row["t"]+60000 <= source["time"] for row in detail["bars"])
    assert any(tr["duration"] == 3 and tr["exit_reason"] == "time"
               for row in frames for tr in row["trades"])


@pytest.mark.parametrize("params,code", [
    ({"risk": .001}, "risk"), ({"fee": 100}, "costs"), ({"capital": 1000000}, "liquidity")])
def test_all_attempts_can_be_rejected_and_reasons_preserved(journal, params, code):
    s = start(journal, **params)
    rows = [s.step() for _ in range(55)]
    rejected = events(rows, "REJECT")
    assert rejected and all(e["code"] == code and e["estimate"] for e in rejected)
    last = s.stop()
    assert last["account"]["equity"] == 10000 and not last["positions"]
    assert last["stats"]["rejections"][code] == len(rejected)


def test_pause_and_general_stop_cancel_pending_and_flatten_open_positions(journal):
    s = start(journal)
    for _ in range(50):
        frame = s.step()
        if frame["positions"]:
            break
    assert frame["positions"]
    paused = s.pause()
    assert paused["state"] == "paused" and paused["time"] == frame["time"]
    with pytest.raises(ValueError):
        s.step()
    s.resume()
    closed = s.stop()
    assert closed["state"] == "stopped" and not closed["positions"]
    assert all(t["exit_reason"] == "manual" for t in closed["trades"])
    assert closed["account"]["closed"] == len(frame["positions"]) + frame["account"]["closed"]
    assert s.stop() == closed
    with pytest.raises(ValueError):
        s.resume()
    assert journal.read(s.id) == closed


@pytest.mark.parametrize("proposal", [None, {}, Proposal("ENTER_LONG", ""), Proposal("BUY", "x"),
    Proposal("ENTER_LONG", "x", {"probability": 1.1}), Proposal("EXIT", "x")])
def test_corrupt_model_cannot_place_orders_or_disable_risk(journal, proposal):
    s = start(journal)
    s.model.decide = lambda _: proposal
    f = s.step()
    assert all(e["code"] == "model" for e in events([f], "REJECT"))
    assert events([f], "REJECT") and f["state"] == "paused" and not f["positions"]


def test_technical_threshold_and_recovery_do_not_duplicate_previous_work(journal):
    s = start(journal, errors=2, scenario="quiet")
    original = s.model.decide
    s.model.decide = lambda _: None
    assert s.step()["state"] == "running"
    assert s.step()["state"] == "paused"
    s.model.decide = original
    s.resume()
    recovered = s.step()
    assert recovered["state"] == "running" and not events([recovered], "REJECT")
    assert [f["seq"] for f in journal.records(s.id)] == list(range(5))


def test_missing_market_stops_before_using_the_next_price(journal, monkeypatch):
    s = start(journal)
    before = s.step()
    original = s.provider.openings
    monkeypatch.setattr(s.provider, "openings", lambda: {"BTC": original()["BTC"]})
    bad = s.step()
    assert bad["state"] == "paused" and bad["time"] == before["time"]
    assert bad["positions"] == before["positions"] and events([bad], "REJECT")
    monkeypatch.setattr(s.provider, "openings", original)
    s.resume()
    good = s.step()
    assert good["time"] == before["time"]+60000
    assert journal.verify(s.id)["frames"] == 5


def test_later_high_low_cannot_change_opening_economics(journal, monkeypatch):
    a, b = start(journal), start(journal)
    for _ in range(50):
        x, y = a.step(), b.step()
        if a.pending:
            break
    assert a.pending
    old = b.provider.next
    def change_after_open():
        batch = old()
        for k, q in batch.items():
            batch[k] = replace(q, bar=replace(q.bar, high=q.bar.high*2, low=q.bar.low/2))
        return batch
    monkeypatch.setattr(b.provider, "next", change_after_open)
    x, y = a.step(), b.step()
    fills = [e for e in x["events"] if e["phase"] == "fill"]
    assert fills and fills == [e for e in y["events"] if e["phase"] == "fill"]
    assert any(t["exit_reason"] == "ambiguous" for t in y["trades"])


def test_append_only_crash_recovery_and_isolated_session(tmp_path):
    db = TradeJournal(tmp_path)
    s = start(db)
    for _ in range(50):
        last = s.step()
        if last["positions"]:
            break
    assert last["positions"]
    db.close()
    db = TradeJournal(tmp_path)
    try:
        assert db.sessions()[0]["interrupted"]
        assert db.read(s.id) == last
        fresh = start(db, model="logistic")
        assert not fresh.last["positions"] and fresh.last["account"]["equity"] == 10000
        assert db.read(s.id) == last and db.read(s.id, 0)["config"]["model"] == "rules"
        with pytest.raises(ValueError):
            db.append(s.id, last)
        with sqlite3.connect(db.path) as conn, pytest.raises(sqlite3.IntegrityError):
            conn.execute("delete from frames where sid=?", (s.id,))
        assert db.verify(s.id)["frames"] == last["seq"]+1
    finally:
        db.close()


def test_tail_error_never_overwrites_committed_snapshot(journal, monkeypatch):
    s = start(journal)
    before = s.step()
    def fail(*args):
        raise OSError("sin espacio")
    monkeypatch.setattr(journal, "append", fail)
    with pytest.raises(OSError):
        s.step()
    assert journal.read(s.id) == before
    assert s.last == before and s.state == "error"
    with pytest.raises(ValueError):
        s.step()


def test_history_paging_detail_exports_and_integrity_are_bound_to_session(journal):
    session = start(journal, scenario="volatile")
    for _ in range(40):
        session.step()
    end = session.stop()
    page = journal.page(session.id, kind="trades")
    assert page["rows"]
    row = page["rows"][0]
    trade = journal.detail(session.id, row["seq"], row["index"], trade=True)
    assert trade["bars"][-1]["t"] < trade["trade"]["closed"]
    assert trade["context"]["time"] <= trade["trade"]["opened"]
    first = journal.page(session.id)
    second = journal.page(session.id, before=first["before"])
    assert first["rows"] and second["rows"]
    assert min(e["seq"] for e in first["rows"]) > max(e["seq"] for e in second["rows"])
    json_path = journal.export(session.id, "json")
    csv_path = journal.export(session.id, "csv")
    raw = json.loads(json_path.read_text("utf8"))
    assert raw["session"] == session.id and len(raw["frames"]) == end["seq"]+1
    assert raw["frames"][0]["config"]["scenario"] == "volatile"
    with csv_path.open(encoding="utf-8-sig", newline="") as f:
        records = list(csv.DictReader(f))
    assert len(records) == sum(len(f["events"]) for f in raw["frames"])
    assert any(e["action"] == "EXIT" and e["net"] for e in records)
    assert {e["session"] for e in records} == {session.id}
    assert journal.export(session.id, "csv") != csv_path
    for suffix in ("../../file", "exe", "", "CSV"):
        with pytest.raises(ValueError):
            journal.export(session.id, suffix)


def test_perf_conventions_no_optimistic_denominators():
    stats = PerformanceAnalytics(D(10000))
    for net in [10, 10, 0, -5, -2, -1, 8]:
        stats.trade(dict(net=D(net), asset="BTC", duration=4))
    result = stats.summary()
    assert result["win_rate"] == pytest.approx(3/7)
    assert result["profit_factor"] == 3.5 and result["expectancy"] == pytest.approx(20/7)
    assert (result["win_streak"], result["loss_streak"], result["mean_duration"]) == (2, 3, 4)
    assert result["average_win"] == pytest.approx(28/3) and result["average_loss"] == pytest.approx(-8/3)
