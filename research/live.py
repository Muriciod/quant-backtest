"""Captura local de mercado USDⓈ-M. Solo GET públicos y recepción WebSocket."""
import argparse
import asyncio
from collections import deque
from contextlib import contextmanager
from decimal import Decimal, DecimalException
import errno
import json
import os
from pathlib import Path
import shutil
import signal
import sys
import time
from urllib.error import HTTPError
from urllib.request import urlopen

import psutil
from websockets.asyncio.client import connect
from websockets.exceptions import WebSocketException

from quant_backtest.l2 import SECOND
from research.live_book import Asset, Sync
from research.live_store import Archive, MAX_JUMP_US, PROFILES, encode, location, usage, verify

ROUTES = {"public": ("depth@100ms", "bookTicker"), "market": ("aggTrade", "markPrice@1s")}
KINDS = {"public": ("depthUpdate","bookTicker"), "market": ("aggTrade","markPriceUpdate")}
STATE = "live-state.json"
DEFAULT = Path.home()/"QuantBacktest"/"Live-0190"
REFRESH_US = 300*SECOND
STREAM_ERRORS = (OSError, WebSocketException, KeyError, ValueError, TypeError, DecimalException)
MIB = 1024**2
# Límites operativos para pilotos largos, independientes de la hipótesis.
BUDGET_PER_SECOND = {"FULL": 200_000, "RESEARCH": 80_000}
SYMBOLS = ("BTCUSDT", "ETHUSDT")


def monotonic_us():
    return time.perf_counter_ns()//1000


def now():
    return time.time_ns()//1000


def measurement(sent, received, server, elapsed):
    offset = (server-(sent+received)/2)/1000
    jump = received-sent-elapsed
    ok = abs(jump) <= MAX_JUMP_US and 0 < elapsed <= 500_000 and abs(offset) <= 100
    return dict(sent_us=sent, received_us=received, server_us=server, offset_ms=offset,
                rtt_ms=elapsed/1000, jump_us=jump, ok=ok)


async def preflight(root, seconds, limit, reserve, profile):
    current = usage(root)
    free = shutil.disk_usage(root).free
    budget = seconds*BUDGET_PER_SECOND[profile]
    rest = Rest()
    samples = []
    for _ in range(3):
        try:
            samples.append(await rest.get(None, "time"))
        except (OSError, KeyError, ValueError, TypeError) as exc:
            samples.append(dict(ok=False, error=str(exc)))
    return dict(profile=profile, seconds=seconds, free=free, used=current, limit=limit,
                reserve=reserve, budget=budget, samples=samples,
                storage_ok=free >= reserve+budget and current+budget <= limit,
                clock_ok=all(s["ok"] for s in samples))


class Rest:
    def __init__(self):
        self.lock = asyncio.Lock()
        self.next = 0

    @staticmethod
    def fetch(symbol, kind):
        url = f"https://fapi.binance.com/fapi/v1/{kind}"
        if kind == "time":
            start = monotonic_us()
            sent = now()
            with urlopen(url, timeout=6) as response:
                server = json.load(response)["serverTime"]*1000
            received = now()
            return measurement(sent,received,server,monotonic_us()-start)
        url += f"?symbol={symbol}"
        if kind == "depth":
            url += "&limit=1000"
        if kind == "fundingRate":
            end = now()//1000
            start = max(1767225600000, end-86_400_000)  # Desde 2026 como mínimo.
            if start > end:
                raise ValueError("Fecha fuera del período permitido")
            url += f"&startTime={start}&endTime={end}&limit=100"
        with urlopen(url, timeout=6) as response:
            data = json.load(response)
        if kind == "fundingRate":
            if not isinstance(data,list) or any(
                row["symbol"] != symbol or not start <= row["fundingTime"] <= end
                or not Decimal(row["fundingRate"]).is_finite() for row in data
            ):
                raise ValueError("Historial de financiación inválido")
        return data

    async def get(self, symbol, kind):
        # Un GET por segundo para todo el proceso, incluso al resincronizar.
        async with self.lock:
            await asyncio.sleep(max(0, self.next-time.monotonic()))
            self.next = time.monotonic()+1
            try:
                return await asyncio.to_thread(self.fetch, symbol, kind)
            except HTTPError as e:
                if e.code in (418,429):
                    wait = e.headers.get("Retry-After","")
                    self.next = time.monotonic()+max(60, int(wait) if wait.isdigit() else 300)
                raise


class Collector:
    def __init__(self, archive, symbols):
        self.archive = archive
        self.assets = {s: Asset(s) for s in symbols}
        self.rest = Rest()
        self.errors = deque(maxlen=20)
        self.clock = None
        self.started = self.last = now()
        self.started_mono = self.mono = monotonic_us()
        self.cut = self.started//SECOND*SECOND
        self.process = psutil.Process()
        self.process.cpu_percent()
        self.peak_ram = self.peak_cpu = 0
        self.window_ram = self.window_cpu = 0

    def advance(self):
        t = now()
        mono = monotonic_us()
        jump = t-self.last-(mono-self.mono)
        if t < self.last or mono < self.mono:
            for a in self.assets.values():
                self.archive.add(a.symbol,self.last,"clock_fault",
                                 dict(observed_us=t, jump_us=jump), self.mono)
            raise RuntimeError("Reloj UTC o monotónico en retroceso")
        self.mono = mono
        if abs(jump) > MAX_JUMP_US:
            self.clock = None
        if t-self.last > 2*SECOND or abs(jump) > MAX_JUMP_US:
            for a in self.assets.values():
                a.sync = Sync()
                a.reset_flow()
                a.oi = None
                a.uncovered = 0
                a.stats["interruptions"] += 1
                a.stats["seconds"] += (t-1-self.cut)//SECOND
                self.archive.add(a.symbol,t,"interruption",
                                 dict(route="public",error="Pausa local",last_us=self.last,
                                      jump_us=jump, local=True), mono)
            self.cut = (t-1)//SECOND*SECOND
        self.last = t
        while self.cut+SECOND < t:
            self.cut += SECOND
            for a in self.assets.values():
                a.sample(self.cut)
        return t

    def log(self, a, kind, data):
        t = self.advance()
        try:
            self.archive.add(a.symbol, t, kind, data, self.mono)
        except OSError as exc:
            if exc.errno == errno.ENOSPC:
                raise
            raise RuntimeError("No se pudo escribir la captura") from exc
        return t

    def error(self, a, route, exc):
        info = dict(route=route, error=f"{type(exc).__name__}: {exc}"[:300],
                    last_us={k:a.latest.get(k) for k in KINDS.get(route,[route])})
        t = self.log(a, "interruption", info)
        self.errors.append(dict(symbol=a.symbol, received_us=t, **info))
        a.stats["interruptions"] += 1

    async def clock_check(self):
        while True:
            try:
                sample = await self.rest.get(None, "time")
            except (KeyError,ValueError,OSError) as exc:
                self.clock = None
                for a in self.assets.values():
                    self.error(a, "time", exc)
            else:
                self.clock = sample
                t = self.advance()
                if self.clock is None:
                    sample = dict(sample,ok=False)
                for a in self.assets.values():
                    self.archive.add(a.symbol,t,"clock",sample,self.mono)
            await asyncio.sleep(300)

    async def interest(self, a):
        while True:
            try:
                msg = await self.rest.get(a.symbol, "openInterest")
                if msg.get("symbol") != a.symbol or not msg.get("time"):
                    raise ValueError("OI inválido")
                a.latest["openInterest"] = self.log(a, "openInterest", msg)
                a.oi = float(msg["openInterest"])
                a.stats["openInterest"] += 1
            except (KeyError, ValueError, OSError) as exc:
                if isinstance(exc, OSError) and exc.errno == errno.ENOSPC:
                    raise
                a.oi = None
                self.error(a, "openInterest", exc)
            await asyncio.sleep(60)

    async def funding(self, a):
        # Registrar la respuesta completa. Los pagos pueden publicarse con retraso.
        while True:
            await asyncio.sleep(300)
            try:
                rows = await self.rest.get(a.symbol,"fundingRate")
            except (KeyError, ValueError, TypeError, DecimalException, OSError) as exc:
                self.error(a,"fundingRate",exc)
            else:
                a.latest["fundingRate"] = self.log(a,"fundingRate",rows)

    def disconnected(self, a, route, exc):
        if isinstance(exc,OSError) and exc.errno == errno.ENOSPC:
            raise exc
        self.error(a,route,exc)
        if route == "public":
            a.stats["invalid_periods"] += 1
        for key in KINDS[route]:
            a.latest.pop(key,None)

    def consume(self, a, route, msg, snapshot=False):
        kind = "snapshot" if snapshot else msg["e"]
        if not snapshot and (kind not in KINDS[route] or msg["s"] != a.symbol):
            raise ValueError("Canal o contrato incorrecto")
        if kind == "depthUpdate" and a.sync.ready:
            age = now()-a.latest["snapshot"]
            if age >= REFRESH_US or (age >= 30*SECOND and a.uncovered >= 3):
                cause = "interval" if age >= REFRESH_US else "coverage"
                self.log(a,"refresh",{"u":a.sync.last, "cause":cause})
                a.sync = Sync()
                a.uncovered = 0
                a.stats["refresh"] += 1
        t = self.log(a, kind, msg)
        a.stats[kind] += 1
        if not snapshot:
            lag = t - msg["E"]*1000
            if lag < 0:
                a.stats["negative_lag"] += 1
            a.latency_sum += lag
            a.latency_max = lag if a.latency_max is None else max(a.latency_max,lag)
            a.stats["messages"] += 1
        if kind in ("depthUpdate","snapshot"):
            sync = a.sync
            ready = sync.ready
            duplicates = sync.duplicates
            if snapshot:
                sync.snapshot(t, msg)
            else:
                if t-a.latest.get(kind,t) > 2*SECOND:
                    raise ValueError("Pausa de profundidad >2 s")
                sync.update(t, msg)
            a.stats["duplicates"] += sync.duplicates-duplicates
            if not snapshot and sync.duplicates > duplicates:
                return
            if sync.ready and not ready:
                self.log(a, "synced", {"u":sync.last})
                a.stats["synced"] += 1
        elif kind == "aggTrade":
            before = a.stats["missing_trades"]
            a.trade(msg)
            if a.stats["missing_trades"] > before:
                self.log(a, "trade_gap", {"previous_us":a.latest.get(kind), "next_id":msg["a"]})
        elif kind == "markPriceUpdate":
            # Solo para la vista. La tasa publicada no acredita un pago de funding.
            a.indication = dict(mark=msg.get("p"), rate=msg.get("r"), mark_us=t,
                                mark_exchange_us=msg["E"] * 1000)
        a.latest[kind] = t

    async def session(self, a, route):
        streams = "/".join(a.symbol.lower()+"@"+name for name in ROUTES[route])
        url = f"wss://fstream.binance.com/{route}/stream?streams={streams}"
        async with connect(url, open_timeout=8, close_timeout=1, max_queue=64) as ws:
            started = self.log(a, "connected", {"route":route})
            a.online.add(route)
            snapshot = None
            recv = None
            try:
                while True:
                    watch = "depthUpdate" if route == "public" else "markPriceUpdate"
                    timeout = (2 if route == "public" else 5) - (now()-a.latest.get(watch,started))/SECOND
                    if timeout <= 0:
                        raise TimeoutError(watch)
                    async with asyncio.timeout(timeout):
                        if snapshot:
                            recv = asyncio.create_task(ws.recv())
                            await asyncio.wait([recv,snapshot],return_when=asyncio.FIRST_COMPLETED)
                            if snapshot.done():
                                self.consume(a,route,snapshot.result(),True)
                                snapshot = None
                        raw = await recv if recv else await ws.recv()
                        recv = None
                    self.consume(a, route, json.loads(raw)["data"])
                    if not snapshot and route == "public" and a.sync.pending:
                        snapshot = asyncio.create_task(self.rest.get(a.symbol, "depth"))
            except STREAM_ERRORS as exc:
                # Marcar el hueco antes de esperar al cierre de transporte.
                self.disconnected(a,route,exc)
            finally:
                # El cierre de transporte puede tardar. Invalidar antes de esperarlo.
                a.online.discard(route)
                if route == "public":
                    a.sync = Sync()
                else:
                    a.reset_flow()
                for task in (recv,snapshot):
                    if task:
                        task.cancel()
                        await asyncio.gather(task, return_exceptions=True)

    async def stream(self, a, route):
        delay = 1
        while True:
            start = time.monotonic()
            try:
                await self.session(a, route)
            except STREAM_ERRORS as exc:
                self.disconnected(a,route,exc)
            if time.monotonic()-start > 30:
                delay = 1
            await asyncio.sleep(delay)
            delay = min(60,delay*2)

    def status(self, reason):
        uptime = (self.last-self.started)/SECOND
        ram = self.process.memory_info().rss
        cpu = self.process.cpu_percent()
        self.peak_ram = max(self.peak_ram,ram)
        self.peak_cpu = max(self.peak_cpu,cpu)
        self.window_ram = max(self.window_ram, ram)
        self.window_cpu = max(self.window_cpu, cpu)
        assets = {}
        for s,a in self.assets.items():
            n = a.stats["messages"]
            assets[s] = dict(routes=sorted(a.online) if not reason else [],
                synchronized=a.sync.ready and not reason, counts=a.stats, latest=a.latest,
                resyncs=max(0,a.stats["synced"]-1), missing_seconds=a.stats["seconds"]-a.stats["book"],
                messages_s=round(n/max(uptime,.001),2),
                mean_lag_ms=round(a.latency_sum/n/1000,3) if n else None,
                max_lag_ms=a.latency_max/1000 if n else None)
        state = dict(session=self.archive.session, started_us=self.started, updated_us=self.last,
                     profile=self.archive.profile, reserve=self.archive.reserve, monotonic_us=self.mono,
                     running=not reason, reason=reason, uptime_s=uptime, assets=assets,clock=self.clock,
                     errors=list(self.errors), bytes=self.archive.used, limit=self.archive.limit,
                     rss=ram, peak_rss=self.peak_ram, cpu_percent=cpu, peak_cpu=self.peak_cpu)
        return state

    def publish(self, reason=None):
        state = self.status(reason)
        path = self.archive.root/STATE
        tmp = path.with_suffix(f".{self.archive.session}.tmp")
        data = encode(dict(state, rows={s:a.row for s,a in self.assets.items()}))
        if (self.archive.used+len(data) > self.archive.limit
                or shutil.disk_usage(path.parent).free < self.archive.reserve+len(data)):
            raise OSError(errno.ENOSPC, "Límite de almacenamiento del estado local")
        old_size = path.stat().st_size if path.exists() else 0
        try:
            with tmp.open("xb") as f:
                f.write(data)
            for retry in range(4):
                try:
                    tmp.replace(path)
                    break
                except PermissionError:
                    if retry == 3:
                        raise
                    time.sleep(.01)
        finally:
            tmp.unlink(missing_ok=True)
        self.archive.used += len(data)-old_size
        return state


async def run(root, symbols, seconds, limit, profile=None, reserve=256*MIB, *, authorized=False,
              stop_event=None, on_state=None):
    root = location(root)
    root.mkdir(parents=True,exist_ok=True)
    check = None
    if seconds >= 3600:
        if not authorized or profile not in PROFILES:
            raise SystemExit("Captura prolongada sin autorización explícita")
        check = await preflight(root,seconds,limit,reserve,profile)
        if not check["clock_ok"] or not check["storage_ok"]:
            raise SystemExit("Captura bloqueada: "+json.dumps(check))
    elif shutil.disk_usage(root).free < reserve+MIB:
        raise SystemExit("Espacio insuficiente para la reserva")
    stop = root/"stop"
    stop.unlink(missing_ok=True)
    prior = json.loads((root/STATE).read_bytes()) if (root/STATE).exists() else {}
    archive = Archive(root, limit, profile, reserve)
    c = Collector(archive,symbols)

    def stopped():
        return stop.exists() or (stop_event is not None and stop_event.is_set())

    def publish():
        state = c.publish()
        if on_state is not None:
            on_state(state, {s: (a.row or {}) | getattr(a, "indication", {})
                             for s, a in c.assets.items()})
        return state

    tasks = []
    reason = "error"
    try:
        with archive:
            for a in c.assets.values():
                c.log(a,"start",dict(previous_us=prior.get("updated_us"), prior_running=prior.get("running"),
                                      profile=profile, symbols=symbols, preflight=check,
                                      started_us=c.started, planned_s=seconds))
                tasks.extend(asyncio.create_task(c.stream(a,r)) for r in ROUTES)
                if "market" in ROUTES:
                    tasks.append(asyncio.create_task(c.interest(a)))
                    tasks.append(asyncio.create_task(c.funding(a)))
            if "market" in ROUTES:
                tasks.append(asyncio.create_task(c.clock_check()))
            try:
                publish()
                deadline = time.monotonic()+seconds
                report = time.monotonic()+1
                metrics = time.monotonic()+10
                while not stopped() and time.monotonic()<deadline:
                    await asyncio.sleep(.1)
                    for task in tasks:
                        if task.done():
                            task.result()
                    c.advance()
                    if time.monotonic() >= report:
                        for s in symbols:
                            archive.flush(s)
                        current = publish()
                        if time.monotonic() >= metrics:
                            for s in symbols:
                                archive.add(s,c.last,"metrics",dict(asset=current["assets"][s],
                                    rss=c.window_ram,cpu=c.window_cpu,bytes=archive.used), c.mono)
                            c.window_ram = c.window_cpu = 0
                            metrics = time.monotonic()+10
                        report += max(1,int(time.monotonic()-report)+1)
                reason = "stop" if stopped() else "duration"
            finally:
                for task in tasks:
                    task.cancel()
                try:
                    if reason != "error":
                        c.advance()
                        for a in c.assets.values():
                            archive.add(a.symbol,c.last,"end",dict(reason=reason,counts=a.stats,
                                        peak_cpu=c.peak_cpu,peak_rss=c.peak_ram,
                                        elapsed_us=c.mono-c.started_mono), c.mono)
                finally:
                    await asyncio.gather(*tasks, return_exceptions=True)
    except OSError as exc:
        if exc.errno != errno.ENOSPC:
            reason = "error"
            raise
        reason = "disk_limit"
        print(f"Captura detenida: {exc}", file=sys.stderr)
    finally:
        try:
            state = c.publish(reason)
        except OSError as exc:
            if exc.errno != errno.ENOSPC:
                raise
            state = c.status("disk_limit")
            print(f"Estado final sin espacio: {exc}", file=sys.stderr)
    return state


@contextmanager
def exclusive(root):
    root.mkdir(parents=True, exist_ok=True)
    with (root/"collector.lock").open("a+b") as lock:
        lock.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:
            raise SystemExit("Ya hay una captura en este directorio")
        yield


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["start","stop","status","assets","errors","storage","quality","panel","preflight","features"])
    parser.add_argument("--base",type=Path,default=DEFAULT)
    parser.add_argument("--series",choices=["pilot","prospective"],default="pilot")
    parser.add_argument("--seconds",type=int,default=300)
    parser.add_argument("--mib",type=int,default=2048)
    parser.add_argument("--profile",choices=PROFILES,default="FULL")
    parser.add_argument("--reserve-mib",type=int,default=4096)
    parser.add_argument("--authorize-long",action="store_true")
    parser.add_argument("--session")
    parser.add_argument("--output",type=Path)
    args = parser.parse_args()
    root = location(args.base/args.series)
    action = args.action
    if args.seconds < 1 or args.mib < 1 or args.reserve_mib < 1:
        parser.error("Duración, cuota o reserva inválida")
    limit, reserve = args.mib*MIB, args.reserve_mib*MIB
    if action == "preflight":
        root.mkdir(parents=True,exist_ok=True)
        result = asyncio.run(preflight(root,args.seconds,limit,reserve,args.profile))
    elif action == "features":
        if not args.session or not args.output:
            parser.error("Indicá --session y --output para una exportación nueva")
        from research.live_features import export
        result = export(root,args.session,args.output)
    elif action == "start":
        with exclusive(root):
            signal.signal(signal.SIGINT, lambda *_: (root/"stop").touch())
            result = asyncio.run(run(root,SYMBOLS,args.seconds,
                                     limit,args.profile,reserve,authorized=args.authorize_long))
    elif action == "stop":
        (root/"stop").touch()
        return
    elif action == "storage":
        result = dict(root=str(root),bytes=usage(root),
                      free=shutil.disk_usage(root if root.exists() else root.anchor).free,
                      open_files=len(list(root.rglob("*.part"))))
    elif action == "quality":
        result = verify(root,args.session)
    elif action == "panel":
        from research.live_panel import serve
        serve(root/STATE)
        return
    else:
        result = json.loads((root/STATE).read_bytes())
        result.pop("rows")
        if result["running"] and now()-result["updated_us"] > 5*SECOND:
            result["running"] = False
            result["reason"] = "stale"
            for a in result["assets"].values():
                a.update(routes=[], synchronized=False)
        if action in ("assets","errors"):
            result = result[action]
    print(json.dumps(result,indent=2))
    if action == "preflight" and not (result["clock_ok"] and result["storage_ok"]):
        sys.exit(2)
    if action == "start" and result["reason"] == "disk_limit":
        sys.exit(2)


if __name__ == "__main__":
    main()
