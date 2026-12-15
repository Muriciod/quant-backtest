"""Preflight y ejecución del piloto técnico de 24 horas en Windows."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import re
import signal
import subprocess

from research.live import MIB, SYMBOLS, exclusive, preflight, run
from research.live_audit import audit, write_report
from research.live_store import location

BASE = Path.home()/"QuantBacktest"/"Market-Data-0200"
SECONDS, QUOTA, RESERVE = 86_400, 8192*MIB, 4096*MIB
REFERENCES = ("time.windows.com", "time.cloudflare.com")
SLEEP_IDLE = "29f6c1db-86da-48c5-9fdb-f2b67b1f44da"


def command(*args):
    try:
        result = subprocess.run(args, capture_output=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return dict(ok=False, output=str(exc))
    output = result.stdout+result.stderr
    try:
        decoded = output.decode("utf-8")
    except UnicodeDecodeError:
        decoded = output.decode("oem", errors="replace")
    return dict(ok=result.returncode == 0, output=decoded.strip())


def ntp_samples(output):
    return [dict(rtt_ms=float(rtt)*1000, offset_ms=float(offset)*1000) for rtt, offset in
            re.findall(r"d:([+\-]\d+[.,]\d+)s\s+o:([+\-]\d+[.,]\d+)s", output.replace(",", "."))]


def idle_disabled(output):
    sleep_line = next((i for i, line in enumerate(output.splitlines()) if SLEEP_IDLE in line), None)
    if sleep_line is None:
        return False
    settings = re.findall(r"0x([0-9a-fA-F]{8})\s*$", "\n".join(output.splitlines()[sleep_line:]), re.M)
    # Los primeros hexadecimales de la sección son mínimo, máximo y paso.
    return settings[3:5] == ["00000000", "00000000"]


def synchronized_source(output):
    leap = re.search(r"(?mi)^(?:Leap Indicator|Indicador de salto)\s*:\s*([0-2])\s*\(", output)
    stratum = re.search(r"(?mi)^(?:Stratum|Capa)\s*:\s*([1-9]|1[0-5])\s*\(", output)
    source = re.search(r"(?mi)^(?:Source|Origen)\s*:\s*(\S+)\s*$", output)
    return source[1] if leap and stratum and source and "." in source[1] else None


def host_checks():
    if os.name != "nt":
        return dict(clock_ok=False, power_ok=False, error="Preflight de Windows requerido")
    import winreg

    service = command("sc.exe", "query", "W32Time")
    running = service["ok"] and bool(re.search(r"(?mi)^\s*(?:STATE|ESTADO)\s*:\s*4\s", service["output"]))
    status = command("w32tm", "/query", "/status", "/verbose")
    source = synchronized_source(status["output"])
    ntp = {host: command("w32tm", "/stripchart", f"/computer:{host}", "/samples:3")
           for host in REFERENCES}
    for result in ntp.values():
        result["samples"] = ntp_samples(result["output"])
    power = command("powercfg", "/query", "SCHEME_CURRENT", "SUB_SLEEP")
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Power") as key:
            hibernate = winreg.QueryValueEx(key, "HibernateEnabled")[0]
    except OSError:
        hibernate = None
    clock_ok = running and status["ok"] and bool(source) and all(
        result["ok"] and len(result["samples"]) == 3 and all(
            abs(sample["offset_ms"]) <= 100 and sample["rtt_ms"] > 0 for sample in result["samples"])
        for result in ntp.values())
    power_ok = power["ok"] and idle_disabled(power["output"]) and hibernate == 0
    return dict(clock_ok=clock_ok, power_ok=power_ok, source=source, service=service,
                running=running, status=status, ntp=ntp, power=power, hibernate_enabled=hibernate)


def checks(base, brief_session):
    root = location(base/"day"/"pilot")
    root.mkdir(parents=True, exist_ok=True)
    capture = asyncio.run(preflight(root, SECONDS, QUOTA, RESERVE, "RESEARCH"))
    host = host_checks()
    try:
        report = audit(base/"brief"/"pilot", brief_session)
        integrity_ok = not (report["integrity"]["sequence_errors"] or report["integrity"]["unfinished"])
        network_ok = all(
            a["completed"] and a["planned_s"] < 3600 and a["coverage"]["book"] > 0
            and all(a["connections"].get(route) == 1 for route in ("public", "market"))
            and not any(a["interruptions"].get(route) for route in ("public", "market", "local"))
            and all(a["received"].values()) for a in report["assets"].values())
        clock_ok = all(a["coverage"]["clock_ok"] > 0 and not a["interruptions"].get("time")
                       and all(sample["ok"] for sample in a["clock"]["samples"])
                       for a in report["assets"].values())
        brief = dict(session=brief_session, integrity_ok=integrity_ok,
                     network_ok=network_ok, clock_ok=clock_ok,
                     coverage={s: a["coverage"] for s, a in report["assets"].items()})
    except (OSError, ValueError, KeyError, TypeError) as exc:
        brief = dict(session=brief_session, integrity_ok=False, network_ok=False, clock_ok=False,
                     error=str(exc))
    fresh_destination = not any(p.name != "collector.lock" for p in root.iterdir())
    approved = (capture["storage_ok"] and capture["clock_ok"] and host["clock_ok"] and host["power_ok"]
                and brief["integrity_ok"] and brief["network_ok"] and brief["clock_ok"] and fresh_destination)
    return dict(approved=approved, destination=str(root), fresh_destination=fresh_destination,
                capture=capture, windows=host, brief=brief)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preflight", "start"))
    parser.add_argument("--base", type=Path, default=BASE)
    parser.add_argument("--brief-session", required=True)
    parser.add_argument("--authorize-long", action="store_true")
    args = parser.parse_args()
    if args.action == "start" and not args.authorize_long:
        parser.error("El inicio requiere autorización explícita")
    base = location(args.base)
    root = location(base/"day"/"pilot")
    with exclusive(root):
        result = checks(base, args.brief_session)
        print(json.dumps(result, indent=2), flush=True)
        if not result["approved"]:
            raise SystemExit(2)
        if args.action == "start":
            signal.signal(signal.SIGINT, lambda *_: (root/"stop").touch())
            state = asyncio.run(run(root, SYMBOLS, SECONDS, QUOTA, "RESEARCH", RESERVE, authorized=True))
            print(json.dumps(state, indent=2), flush=True)
            if state["reason"] == "disk_limit":
                raise SystemExit(2)
            print(write_report(root, state["session"], base/"audits"/state["session"], reserve=RESERVE))


if __name__ == "__main__":
    main()
