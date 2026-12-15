"""Casos calculados de la captura 0.19.0. Sin red ni datos de mercado."""
import asyncio
import errno
import json
import subprocess
import sys

import pytest
import zstandard as zstd

from research import live
from research.live_features import export, features
from research.live_store import Archive, compact, records, segments, verified, verify

BTC = "BTCUSDT"
T = 1798761600000000
S = 1_000_000
SNAP = dict(lastUpdateId=10, E=T//1000, bids=[["99.99","3.00"],["99.00","1"]],
            asks=[["100.01","1"],["101.00","1"]])
DIFF = dict(e="depthUpdate",s=BTC,E=T//1000,U=9,u=11,pu=8,b=[["99.99","3"]],a=[])


def stream():
    yield 0, "start", {}
    yield 1, "connected", {"route":"market"}
    yield 2, "clock", {"received_us":T,"ok":True,"rtt_ms":20,"offset_ms":10}
    yield 3, "depthUpdate", DIFF
    yield 4, "snapshot", SNAP
    yield 5, "synced", {"u":11}
    yield 6, "openInterest", {"openInterest":"43.20"}
    for i in range(1,7):
        yield i*S-2, "bookTicker", {"u":i}
        yield i*S-1, "bookTicker", {"u":i+1}
        yield i*S, "depthUpdate", DIFF | dict(U=11+i,u=11+i,pu=10+i)
        yield i*S, "aggTrade", dict(p="100",q="2",a=i,m=i%2==0)
    yield 6*S+1, "interruption", {"route":"public"}
    yield 7*S+1, "end", {"counts":{}}


def test_profiles_lossless_replay_and_same_features(tmp_path):
    result = {}
    for profile in ("FULL","RESEARCH"):
        root = tmp_path/profile
        expected = []
        with Archive(root,10**7,profile) as a:
            for n,(dt,kind,data) in enumerate(stream()):
                a.add(BTC,T+dt,kind,data,n)
                if profile == "FULL" or kind != "bookTicker" or dt%S == S-2:
                    expected.append(dict(received_us=T+dt,monotonic_us=n,kind=kind,data=data))
        events = [r for _,r in verified(segments(root))]
        assert events == expected
        assert verify(root)["sequence_errors"] == 0
        result[profile] = list(features(BTC,events))
        path = tmp_path/(profile+".jsonl.zst")
        export(root,a.session,path)
        with zstd.open(path,"rt",encoding="utf8") as f:
            assert [json.loads(line) for line in f] == [dict(session=a.session,**r) for r in result[profile]]
        with pytest.raises(ValueError):
            export(root,a.session,path)
    rows = result["FULL"]
    assert rows == result["RESEARCH"] and len(rows) == 7
    assert rows[3]["signal"] is None and rows[4]["signal"] == .5
    assert rows[1]["mid"] == 100 and rows[1]["spread_bp"] == 2
    assert rows[1]["depth"] == [[3,1]]*3 and rows[1]["oi"] == 43.2
    assert rows[1]["cvd"] == 0 and rows[1]["buy"] == 0 and rows[1]["sell"] == 2
    assert rows[4]["clock_ok"] and not rows[-1]["synchronized"] and rows[-1]["obi"] is None


@pytest.mark.parametrize("prices",[["0.01","1234567890123456.99","3.00","3.00"],
                                   ["99.0","99.00","010.00","1E-8"], []])
def test_exact_price_strings(tmp_path,prices):
    event = DIFF | dict(b=[[p,"0.0000"] for p in prices],extra="preservado")
    path = tmp_path/"test.zst"
    path.write_bytes(zstd.ZstdCompressor().compress(compact(T,123,"depthUpdate",event)))
    assert list(records(path))[0]["data"] == event


def test_missing_hour_detected_even_without_its_metadata(tmp_path):
    with Archive(tmp_path,10**7,"FULL") as a:
        for i in range(3):
            a.add(BTC,T+i*3600*S,"sample",{})
    files = segments(tmp_path)
    assert len(list(verified(files))) == 3
    with pytest.raises(ValueError,match="Segmento"):
        list(verified(files[::2]))
    files[1].write_bytes(b"x")
    with pytest.raises(ValueError,match="SHA"):
        verify(tmp_path)


def test_monotonic_regression(tmp_path):
    with Archive(tmp_path,10**7,"FULL") as a:
        a.add(BTC,T,"start",{},14)
        a.add(BTC,T+1,"end",{"counts":{}},13)
    with pytest.raises(ValueError,match="Reloj"):
        verify(tmp_path)


@pytest.mark.parametrize("offset,elapsed,jump,ok",[(834,450,0,False),(5,70,0,True),
                                                     (0,800,0,False),(0,150,70,False)])
def test_request_time_quality(offset,elapsed,jump,ok):
    end = T+(elapsed+jump)*1000
    m = live.measurement(T,end,(T+end)//2+offset*1000,elapsed*1000)
    assert m["offset_ms"] == offset and m["rtt_ms"] == elapsed and m["ok"] == ok


def test_wall_jump_resets_and_backward_stops(tmp_path,monkeypatch):
    times = iter([T,T+100_000,T+5])
    monkeypatch.setattr(live,"now",lambda:next(times))
    monkeypatch.setattr(live,"monotonic_us",lambda:100)
    with Archive(tmp_path,10**7,"FULL") as a:
        c = live.Collector(a,[BTC])
        c.clock = {"ok":True}
        c.advance()
        assert not c.clock and c.assets[BTC].stats["interruptions"] == 1
        with pytest.raises(RuntimeError):
            c.advance()
    assert verify(tmp_path)["counts"]["clock_fault"] == 1


def test_long_guard_no_network(tmp_path,monkeypatch):
    async def sample(*args):
        return {"ok":False}
    monkeypatch.setattr(live.Rest,"get",sample)
    with pytest.raises(SystemExit,match="autorización"):
        asyncio.run(live.run(tmp_path,[BTC],86400,10**10,"RESEARCH"))
    with pytest.raises(SystemExit,match="bloqueada"):
        asyncio.run(live.run(tmp_path,[BTC],86400,10**10,"RESEARCH",authorized=True))
    report = asyncio.run(live.preflight(tmp_path,86400,1,0,"RESEARCH"))
    assert not report["storage_ok"] and len(report["samples"]) == 3
    assert not list(tmp_path.iterdir())


def test_physical_reserve_keeps_prior_block(tmp_path,monkeypatch):
    with pytest.raises(OSError) as exc:
        with Archive(tmp_path,10**7,"RESEARCH",reserve=1024) as a:
            a.add(BTC,T,"start",{})
            a.flush(BTC)
            monkeypatch.setattr(live.shutil,"disk_usage",lambda _:type("Disk",(),{"free":1024}))
            a.add(BTC,T+1,"sample",{})
    assert exc.value.errno == errno.ENOSPC and verify(tmp_path)["events"] == 1


def test_hard_exit_and_restart_isolated(tmp_path,monkeypatch):
    code = """
import os,sys
from pathlib import Path
from research.live_store import Archive
a = Archive(Path(sys.argv[1]),10**7,"RESEARCH")
a.add("BTCUSDT",1798761600000000,"start",{})
a.flush("BTCUSDT")
os._exit(23)
"""
    assert subprocess.run([sys.executable,"-c",code,str(tmp_path)]).returncode == 23
    part, = tmp_path.rglob("*.part")
    before = part.read_bytes()
    monkeypatch.setattr(live,"ROUTES",{})
    state = asyncio.run(live.run(tmp_path,[BTC],.05,10**7,"RESEARCH"))
    assert state["reason"] == "duration" and part.read_bytes() == before
    with pytest.raises(ValueError,match="incompletos"):
        verify(tmp_path)
    assert verify(tmp_path,state["session"])["unfinished"] == 0


def test_refresh_when_band_missing(tmp_path,monkeypatch):
    monkeypatch.setattr(live,"now",lambda:T)
    with Archive(tmp_path,10**7,"RESEARCH") as archive:
        c = live.Collector(archive,[BTC])
        a = c.assets[BTC]
        c.consume(a,"public",DIFF)
        c.consume(a,"public",SNAP | dict(asks=[["100.01","1"]]),True)
        for i in range(3):
            a.sample(T+i*S)
        assert a.uncovered == 3 and a.row["book"]["obi"] is None
        a.latest["snapshot"] -= 30*S
        c.consume(a,"public",DIFF | dict(U=12,u=13,pu=11))
        assert not a.sync.ready
        c.consume(a,"public",SNAP | dict(lastUpdateId=12),True)
        assert a.sync.ready and a.stats["refresh"] == 1
    assert verify(tmp_path)["sequence_errors"] == 0


def test_sequenced_ties_keep_last_batch_without_moving_utc():
    book = live.Sync()
    book.update(T,DIFF)
    book.snapshot(T+1,SNAP)
    book.update(T+2,DIFF | dict(U=12,u=12,pu=11))
    book.update(T+2,DIFF | dict(U=13,u=13,pu=12,b=[["99.99","7"]]))
    assert book.book.local == T+2 and book.book.top()[1] == 7
    with pytest.raises(ValueError,match="Discontinuidad"):
        book.update(T+2,DIFF | dict(U=15,u=15,pu=14))


def test_export_recovers_only_after_logged_gap_and_new_bridge():
    events = [(0,"start",{}),(1,"depthUpdate",DIFF),(2,"snapshot",SNAP),
              (S,"depthUpdate",DIFF | dict(U=15,u=16,pu=14)),
              (S+1,"interruption",{"route":"public"}),(2*S+1,"depthUpdate",DIFF),
              (2*S+2,"snapshot",SNAP),(3*S+1,"end",{"counts":{}})]
    def replay(rows):
        return list(features(BTC,(dict(received_us=T+t,kind=k,data=m) for t,k,m in rows)))
    assert [row["obi"] for row in replay(events)] == [None,None,.5]
    with pytest.raises(ValueError):
        replay(events[:4]+events[5:])


def test_funding_query_bounded_and_distinct_from_mark(monkeypatch):
    import io
    calls = []
    paid = {"symbol":BTC,"fundingTime":T//1000,"fundingRate":"0.00001000","markPrice":"100"}
    def fetch(url, timeout):
        calls.append(url)
        return io.BytesIO(json.dumps([paid]).encode())
    monkeypatch.setattr(live,"now",lambda:T)
    monkeypatch.setattr(live,"urlopen",fetch)
    assert live.Rest.fetch(BTC,"fundingRate") == [paid]
    assert "startTime=1798675200000" in calls[0] and "endTime=1798761600000" in calls[0]
    monkeypatch.setattr(live,"now",lambda:1767225600000000)
    with pytest.raises(ValueError):
        live.Rest.fetch(BTC,"fundingRate")
    assert "startTime=1767225600000" in calls[1]


def test_missing_entire_contract_is_detected(tmp_path):
    with Archive(tmp_path,10**7,"FULL") as a:
        a.add(BTC,T,"start",dict(symbols=[BTC,"ETHUSDT"]))
        a.add(BTC,T+1,"end",dict(counts={}))
    with pytest.raises(ValueError,match="contrato"):
        verify(tmp_path)


def test_quality_reports_clock_failures_and_jumps(tmp_path):
    with Archive(tmp_path,10**7,"RESEARCH") as a:
        a.add(BTC,T,"clock",dict(ok=False,offset_ms=834,rtt_ms=448),1)
        a.add(BTC,T+100_000,"interruption",dict(route="public",jump_us=98_000),2001)
        a.add(BTC,T+110_000,"clock",dict(ok=True,offset_ms=42,rtt_ms=211),12001)
    timing = verify(tmp_path)["timing"]
    assert timing["untrusted"] == 1 and timing["jumps"] == 1
    assert timing["max_rtt_ms"] == 448 and timing["max_abs_offset_ms"] == 834


def test_short_write_never_seals_corrupt_segment(tmp_path,monkeypatch):
    from pathlib import Path
    with pytest.raises(OSError):
        with Archive(tmp_path,10**7,"FULL") as a:
            a.add(BTC,T,"start",{})
            a.flush(BTC)
            a.add(BTC,T+1,"sample",{})
            original = Path.open
            def fail(path,mode,*args,**kwargs):
                if mode == "ab":
                    with original(path,mode) as f:
                        f.write(b"partial")
                    raise OSError(errno.ENOSPC,"partial")
                return original(path,mode,*args,**kwargs)
            monkeypatch.setattr(Path,"open",fail)
    assert list(tmp_path.rglob("*.part")) and not list(tmp_path.rglob("*.meta"))


def test_clock_jump_while_logging_probe_invalidates_both_symbols(tmp_path,monkeypatch):
    async def probe(*args):
        return dict(ok=True,received_us=T,rtt_ms=90,offset_ms=12)
    async def run_probe(c):
        task = asyncio.create_task(c.clock_check())
        await asyncio.sleep(0)
        task.cancel()
        await asyncio.gather(task,return_exceptions=True)
    times = iter([T,T+100_000,T+100_010])
    monkeypatch.setattr(live,"now",lambda:next(times))
    monkeypatch.setattr(live,"monotonic_us",lambda:100)
    with Archive(tmp_path,10**7,"FULL") as archive:
        c = live.Collector(archive,[BTC,"ETHUSDT"])
        monkeypatch.setattr(c.rest,"get",probe)
        asyncio.run(run_probe(c))
    assert verify(tmp_path)["timing"]["untrusted"] == 2
