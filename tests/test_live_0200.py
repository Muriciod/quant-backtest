"""Controles del piloto de confiabilidad sin red ni series históricas."""
from collections import Counter
import sys
from xml.etree import ElementTree

import pytest

from research import live_pilot
from research.live import SYMBOLS
from research.live_audit import audit, write_report
from research.live_store import Archive

T = 1798761600000000
S = 1_000_000


def make_session(root):
    with Archive(root, 10**7, "RESEARCH") as archive:
        for symbol in SYMBOLS:
            counts = Counter()

            def add(offset, kind, data):
                counts[kind] += 1
                archive.add(symbol, T+offset, kind, data, offset)

            add(0, "start", dict(started_us=T, planned_s=8, symbols=SYMBOLS, profile="RESEARCH"))
            add(1, "connected", dict(route="public"))
            add(2, "connected", dict(route="market"))
            add(3, "clock", dict(received_us=T, ok=True, offset_ms=1, rtt_ms=20))
            diff = dict(E=T//1000, b=[["99.99","3"]], a=[], U=9, u=11, pu=8)
            add(4, "depthUpdate", diff)
            add(5, "snapshot", dict(lastUpdateId=10, E=T//1000, bids=[["99.99","3"],["99.00","1"]],
                                    asks=[["100.01","1"],["101.00","1"]]))
            add(6, "synced", dict(u=11))
            add(7, "bookTicker", {})
            add(8, "bookTicker", {})
            for i in range(1, 7):
                add(i*S, "depthUpdate", diff | dict(U=11+i, u=11+i, pu=10+i))
            add(6*S+1, "interruption", dict(route="public"))
            add(7*S+1, "end", dict(counts=dict(counts, messages=9), reason="stop",
                                    elapsed_us=7*S+1, peak_cpu=12, peak_rss=1234))
    return archive.session


def test_audit_keeps_scheduled_denominator_and_checks_external_inventory(tmp_path):
    root = tmp_path/"capture"
    session = make_session(root)
    report = audit(root, session)
    btc = report["assets"]["BTCUSDT"]
    assert report["deterministic"] and not report["pilot_complete"] and not report["technical_95pct"]
    assert btc["coverage"] == dict(replayed=7, book=6, clock_ok=7, signal=2, both_5=6, both_10=6,
                                   both_25=6, valid=2, invalid=6, absent=1)
    assert [g["seconds"] for g in btc["gaps"]["valid"]] == [4, 2]
    assert btc["received"]["bookTicker"] == 2 and btc["records"]["bookTicker"] == 1
    assert btc["interruptions"] == {"public": 1}
    output = write_report(root, session, tmp_path/"audit", report["inventory"])
    assert ElementTree.parse(output/"recursos.svg").getroot().tag.endswith("svg")
    assert audit(root, session, report["inventory"]) == report
    with pytest.raises(ValueError, match="inventario"):
        audit(root, session, report["inventory"][:-1])
    with pytest.raises(ValueError, match="directorio nuevo"):
        write_report(root, session, output)


def test_diagnostics_parse_windows_values():
    assert live_pilot.ntp_samples("13:03:41, d:+00,0145000s o:-00,0380000s") == [
        dict(rtt_ms=14.5, offset_ms=-38)]
    output = live_pilot.SLEEP_IDLE + "\n0x00000000\n0xffffffff\n0x00000001\n0x00000000\n"
    assert live_pilot.idle_disabled(output + "0x00000000")
    assert not live_pilot.idle_disabled(output + "0x0000012c")
    status = "Indicador de salto: 0(ninguna advertencia)\nCapa: 5 (SNTP)\nOrigen: time.windows.com,0x9"
    assert live_pilot.synchronized_source(status) == "time.windows.com,0x9"
    assert live_pilot.synchronized_source(status.replace("0(", "3(")) is None
    assert live_pilot.synchronized_source(status.replace("5 (", "0 (")) is None


def test_required_clock_and_explicit_authorization(tmp_path, monkeypatch):
    async def preflight(*args):
        return dict(clock_ok=False, storage_ok=True)

    monkeypatch.setattr(live_pilot, "preflight", preflight)
    monkeypatch.setattr(live_pilot, "host_checks", lambda: dict(clock_ok=True, power_ok=True))
    session = make_session(tmp_path/"brief"/"pilot")
    result = live_pilot.checks(tmp_path, session)
    assert result["capture"]["storage_ok"] and result["brief"]["integrity_ok"] and not result["approved"]
    monkeypatch.setattr(sys, "argv", ["live_pilot", "start", "--base", str(tmp_path), "--brief-session", session])
    with pytest.raises(SystemExit, match="2"):
        live_pilot.main()
    assert not (tmp_path/"day"/"pilot"/"collector.lock").exists()
