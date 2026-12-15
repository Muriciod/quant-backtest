"""Contratos sintéticos de la captura pública."""
import asyncio
from decimal import Decimal
import errno
import gzip
import json
import time

import pytest

from research import live

BTC = "BTCUSDT"
T = 1798761600000000
SNAP = dict(lastUpdateId=10, E=T//1000, T=T//1000,
            bids=[["99.99","1"],["99","2"]], asks=[["100.01","1"],["101","1"]])


def diff(u=11, pu=8):
    return dict(e="depthUpdate", E=T//1000, T=T//1000, s=BTC, U=pu+1, u=u, pu=pu,
                b=[["99.99","3"]], a=[])


def test_buffer_duplicates_and_loss():
    book = live.Sync()
    book.update(T, diff(8, 5))
    book.update(T+1, diff())
    book.update(T+2, diff())
    book.update(T+3, diff(13, 11))
    assert not book.ready
    book.snapshot(T+4, SNAP)
    assert book.ready and book.last == 13 and book.duplicates == 1
    assert book.sample(T+100, Decimal("2"))["obi"] == .5
    with pytest.raises(ValueError):
        book.update(T+101, diff(17, 15))
    assert not book.ready


def test_snapshot_ahead_needs_bridge():
    b = live.Sync()
    b.update(T, diff(8, 5))
    b.snapshot(T+1, SNAP)
    assert not b.ready
    b.update(T+2, diff(10))
    assert b.ready
    with pytest.raises(ValueError):
        b.update(T+3000000, diff(12, 10))
    assert not b.ready


def test_refresh_requires_new_bridge(tmp_path, monkeypatch):
    monkeypatch.setattr(live,"REFRESH_US",100)
    times = iter([T,T+1,T+2,T+3,T+110,T+111,T+112,T+113,T+114])
    monkeypatch.setattr(live,"now",lambda: next(times))
    with live.Archive(tmp_path,10**7) as archive:
        c = live.Collector(archive,[BTC])
        a = c.assets[BTC]
        c.consume(a,"public",diff())
        c.consume(a,"public",SNAP,True)
        assert a.sync.ready
        c.consume(a,"public",diff(14,11))
        assert not a.sync.ready
        c.consume(a,"public",SNAP | {"lastUpdateId":13},True)
        assert a.sync.ready and a.stats["synced"] == 2
    assert live.verify(tmp_path)["sequence_errors"] == 0


def test_retry_after_shared_by_requests(monkeypatch):
    def limited(*args):
        raise live.HTTPError("https://fapi.binance.com",429,"Slow down",{"Retry-After":"180"},None)
    rest = live.Rest()
    monkeypatch.setattr(rest,"fetch",limited)
    start = time.monotonic()
    with pytest.raises(live.HTTPError):
        asyncio.run(rest.get(BTC,"depth"))
    assert rest.next >= start+180


def test_no_concurrent_start(tmp_path):
    with live.exclusive(tmp_path):
        with pytest.raises(SystemExit):
            with live.exclusive(tmp_path):
                pytest.fail("Dos procesos simultáneos")


def test_rejects_wrong_symbol(tmp_path):
    with live.Archive(tmp_path,10**7) as archive:
        c = live.Collector(archive,[BTC])
        a = c.assets[BTC]
        with pytest.raises(ValueError):
            c.consume(a,"public",diff() | {"s":"ETHUSDT"})
        assert not a.sync.ready


@pytest.mark.parametrize("changes", [dict(lastUpdateId=5),dict(bids=[]),
    dict(asks=[["98","2"]]),dict(bids=[["99","2"],["99","1"]]),dict(lastUpdateId=-1)])
def test_bad_snapshot(changes):
    b = live.Sync()
    b.update(T, diff())
    with pytest.raises(ValueError):
        b.snapshot(T+1, SNAP | changes)
    assert not b.ready


def test_storage_midnight_restart_and_corruption(tmp_path):
    for start in [T-1, T+10]:
        with live.Archive(tmp_path, 10**7) as a:
            a.add(BTC, start, "depthUpdate", diff())
            a.add(BTC, start+1, "depthUpdate", diff(14, 11))
    files = sorted(tmp_path.rglob("*.gz"))
    assert len(files) == 3
    assert live.verify(tmp_path)["events"] == 4
    assert json.loads(gzip.open(files[0]).read())["received_us"] == T-1
    files[0].write_bytes(b"broken")
    with pytest.raises(ValueError):
        live.verify(tmp_path)


def test_quota_keeps_old_files(tmp_path):
    old = tmp_path/"old"
    old.write_bytes(b"x"*500)
    with pytest.raises(OSError) as e:
        with live.Archive(tmp_path, 501) as a:
            a.add(BTC, T, "depthUpdate", diff())
    assert e.value.errno == errno.ENOSPC and old.stat().st_size == 500


def test_refuses_cloud_and_git(tmp_path):
    with pytest.raises(ValueError):
        live.location(tmp_path/"OneDrive - test"/"live")
    (tmp_path/".git").mkdir()
    with pytest.raises(ValueError):
        live.location(tmp_path/"nested")


def test_trade_gap_and_duplicate():
    a = live.Asset(BTC)
    event = dict(s=BTC, e="aggTrade", a=10, m=True, p="100", q="2", E=T//1000)
    a.trade(event)
    a.trade(event)
    assert a.cvd == -2
    a.trade(event | dict(a=12, m=False))
    assert a.cvd == 2 and a.stats["missing_trades"] == 1


def test_disconnect_reconnect_and_stop(tmp_path, monkeypatch):
    class Socket:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def recv(self):
            if not hasattr(self, "first"):
                self.first = True
                return json.dumps({"data": diff()})
            await asyncio.sleep(.05)
            if not hasattr(Socket, "lost"):
                Socket.lost = True
                raise ConnectionError("lost")
            (tmp_path/"stop").touch()
            await asyncio.sleep(20)

    monkeypatch.setattr(live, "connect", lambda *args, **kwargs: Socket())
    async def rest(self, symbol, kind):
        return SNAP
    monkeypatch.setattr(live.Rest, "get", rest)
    monkeypatch.setattr(live, "ROUTES", {"public": ("depth@100ms","bookTicker")})
    state = asyncio.run(live.run(tmp_path, [BTC], 5, 10**7))
    assert state["reason"] == "stop"
    assert state["assets"][BTC]["counts"]["synced"] == 2
    assert state["assets"][BTC]["counts"]["interruptions"] == 1
    assert live.verify(tmp_path)["events"] >= 8
    assert not list(tmp_path.rglob("*.part"))
    state = asyncio.run(live.run(tmp_path, [BTC], .3, 10**7))
    assert state["reason"] == "stop"
    assert len(list(tmp_path.rglob("*.gz"))) == 2


def test_two_assets_quota_seals_previous_blocks(tmp_path):
    with pytest.raises(OSError):
        with live.Archive(tmp_path, 20000) as archive:
            for symbol in (BTC, "ETHUSDT"):
                archive.add(symbol,T,"start",{})
                archive.flush(symbol)
                archive.add(symbol,T+1,"sample",{"x":list(range(15000))})
    assert not list(tmp_path.rglob("*.part"))
    assert live.verify(tmp_path)["events"] == 2


def test_unreliable_clock_is_visible_and_never_corrected(tmp_path):
    with live.Archive(tmp_path,10**7) as archive:
        c = live.Collector(archive,[BTC])
        c.consume(c.assets[BTC], "public", diff() | {"E":live.now()//1000+5000})
        assert c.status(None)["assets"][BTC]["counts"]["negative_lag"] == 1
    assert live.verify(tmp_path)["counts"]["depthUpdate"] == 1


def test_disk_full_stops_and_notifies(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(live, "ROUTES", {})
    state = asyncio.run(live.run(tmp_path,[BTC],.01,1))
    assert state["reason"] == "disk_limit" and not state["running"]
    assert capsys.readouterr().err


def test_panel_local_handlers(tmp_path):
    from research.live_panel import handler
    from http.server import HTTPServer
    from threading import Thread
    from urllib.request import urlopen
    from urllib.error import HTTPError
    path = tmp_path/live.STATE
    path.write_bytes(b'{"running":false}')
    with HTTPServer(("127.0.0.1",0),handler(path)) as server:
        worker = Thread(target=server.serve_forever)
        worker.start()
        url = f"http://127.0.0.1:{server.server_port}"
        try:
            assert b"canvas" in urlopen(url).read()
            assert json.load(urlopen(url+"/state")) == {"running":False}
            with pytest.raises(HTTPError):
                urlopen(url+"/collector.lock")
        finally:
            server.shutdown()
            worker.join()


def test_quality_checks_sequence_and_flags_missing_end(tmp_path):
    with live.Archive(tmp_path,10**7) as a:
        a.add(BTC,T,"start",{})
        a.add(BTC,T+1,"depthUpdate",diff())
        a.add(BTC,T+2,"snapshot",SNAP)
        a.add(BTC,T+3,"synced",{"u":11})
        a.add(BTC,T+4,"depthUpdate",diff(19,15))
    quality = live.verify(tmp_path)
    assert quality["sequence_errors"] == 1 and quality["unfinished"] == 1


def test_disconnect_invalidates_before_socket_close(tmp_path,monkeypatch):
    async def check(c,a):
        closing = asyncio.Event()
        class Socket:
            async def __aenter__(self):
                return self

            async def __aexit__(self,*args):
                closing.set()
                await asyncio.sleep(10)

            async def recv(self):
                raise ConnectionError("lost")
        monkeypatch.setattr(live,"connect",lambda *args,**kwargs: Socket())
        task = asyncio.create_task(c.stream(a,"public"))
        try:
            await asyncio.wait_for(closing.wait(),1)
            assert not a.sync.ready and "public" not in a.online
        finally:
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)

    with live.Archive(tmp_path,10**7) as archive:
        c = live.Collector(archive,[BTC])
        a = c.assets[BTC]
        c.consume(a,"public",diff())
        c.consume(a,"public",SNAP,True)
        asyncio.run(check(c,a))


def test_no_interpolation_after_suspend(tmp_path,monkeypatch):
    monkeypatch.setattr(live,"now",lambda: T+1)
    c = live.Collector(live.Archive(tmp_path,10**7),[BTC])
    a = c.assets[BTC]
    c.consume(a,"public",diff())
    c.consume(a,"public",SNAP,True)
    monkeypatch.setattr(live,"now",lambda: c.started+10_000_000)
    c.advance()
    assert a.stats["seconds"] == 10 and a.stats["book"] == 0
    assert not a.sync.ready


def test_bad_buffer_cannot_expose_partial_book():
    b = live.Sync()
    b.update(T,diff())
    b.update(T+1,diff(15,13))
    with pytest.raises(ValueError):
        b.snapshot(T+2,SNAP)
    assert not b.ready
