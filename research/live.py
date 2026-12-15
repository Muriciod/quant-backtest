"""Captura local de mercado USDⓈ-M. Solo GET públicos y recepción WebSocket."""
import argparse
import asyncio
from collections import deque
from contextlib import contextmanager
from decimal import DecimalException
import errno
import json
import os
from pathlib import Path
import signal
import sys
import time
from urllib.error import HTTPError
from urllib.request import urlopen

import psutil
from websockets.asyncio.client import connect
from websockets.exceptions import WebSocketException

from quant_backtest.l2 import SECOND
from research.live_book import Asset, Sync, WIDTHS
from research.live_store import Archive, encode, location, usage, verify

ROUTES = {"public": ("depth@100ms", "bookTicker"), "market": ("aggTrade", "markPrice@1s")}
KINDS = {"public": ("depthUpdate","bookTicker"), "market": ("aggTrade","markPriceUpdate")}
STATE = "live-state.json"
DEFAULT = Path.home()/"QuantBacktest"/"Live-0180"
REFRESH_US = 300*SECOND


def now():
    return time.time_ns()//1000


class Rest:
    def __init__(self):
        self.lock = asyncio.Lock()
        self.next = 0

    @staticmethod
    def fetch(symbol, kind):
        url = f"https://fapi.binance.com/fapi/v1/{kind}"
        if kind == "time":
            sent = now()
            with urlopen(url, timeout=6) as response:
                server = json.load(response)["serverTime"]*1000
            received = now()
            return dict(sent_us=sent,received_us=received,server_us=server,
                        offset_ms=(server-(sent+received)/2)/1000,rtt_ms=(received-sent)/1000)
        url += f"?symbol={symbol}"
        if kind == "depth":
            url += "&limit=1000"
        with urlopen(url, timeout=6) as response:
            return json.load(response)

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
        self.cut = self.started//SECOND*SECOND
        self.process = psutil.Process()
        self.process.cpu_percent()
        self.peak_ram = self.peak_cpu = 0

    def advance(self):
        t = now()
        if t < self.last:
            raise RuntimeError("Reloj UTC en retroceso")
        if t-self.last > 2*SECOND:
            for a in self.assets.values():
                a.sync = Sync()
                a.reset_flow()
                a.stats["interruptions"] += 1
                a.stats["seconds"] += (t-1-self.cut)//SECOND
                self.archive.add(a.symbol,t,"interruption",
                                 dict(route="public",error="Pausa local",last_us=self.last))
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
            self.archive.add(a.symbol, t, kind, data)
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
                self.clock = await self.rest.get(None, "time")
            except (KeyError,ValueError,OSError) as exc:
                self.error(next(iter(self.assets.values())), "time", exc)
            else:
                for a in self.assets.values():
                    self.log(a,"clock",self.clock)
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

    def consume(self, a, route, msg, snapshot=False):
        kind = "snapshot" if snapshot else msg["e"]
        if not snapshot and (kind not in KINDS[route] or msg["s"] != a.symbol):
            raise ValueError("Canal o contrato incorrecto")
        if kind == "depthUpdate" and a.sync.ready and now()-a.latest["snapshot"] >= REFRESH_US:
            self.log(a,"refresh",{"u":a.sync.last})
            a.sync = Sync()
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
            except (OSError, WebSocketException, KeyError, ValueError, TypeError, DecimalException) as exc:
                if isinstance(exc,OSError) and exc.errno == errno.ENOSPC:
                    raise
                self.error(a, route, exc)
                if route == "public":
                    a.stats["invalid_periods"] += 1
                for key in KINDS[route]:
                    a.latest.pop(key, None)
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
                     running=not reason, reason=reason, uptime_s=uptime, assets=assets,clock=self.clock,
                     errors=list(self.errors), bytes=self.archive.used, limit=self.archive.limit,
                     rss=ram, peak_rss=self.peak_ram, cpu_percent=cpu, peak_cpu=self.peak_cpu)
        return state

    def publish(self, reason=None):
        state = self.status(reason)
        path = self.archive.root/STATE
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(encode(dict(state, rows={s:a.row for s,a in self.assets.items()})))
        for retry in range(4):
            try:
                tmp.replace(path)
                break
            except PermissionError:
                if retry == 3:
                    raise
                time.sleep(.01)
        return state


async def run(root, symbols, seconds, limit):
    root = location(root)
    root.mkdir(parents=True,exist_ok=True)
    stop = root/"stop"
    stop.unlink(missing_ok=True)
    prior = json.loads((root/STATE).read_bytes()) if (root/STATE).exists() else {}
    archive = Archive(root, limit)
    c = Collector(archive,symbols)
    tasks = []
    reason = "error"
    try:
        with archive:
            for a in c.assets.values():
                c.log(a,"start",dict(previous_us=prior.get("updated_us"), prior_running=prior.get("running")))
                tasks.extend(asyncio.create_task(c.stream(a,r)) for r in ROUTES)
                if "market" in ROUTES:
                    tasks.append(asyncio.create_task(c.interest(a)))
            if "market" in ROUTES:
                tasks.append(asyncio.create_task(c.clock_check()))
            c.publish()
            deadline = time.monotonic()+seconds
            report = time.monotonic()+1
            metrics = time.monotonic()+60
            try:
                while not stop.exists() and time.monotonic()<deadline:
                    await asyncio.sleep(.1)
                    for task in tasks:
                        if task.done():
                            task.result()
                    c.advance()
                    if time.monotonic() >= report:
                        for s in symbols:
                            archive.flush(s)
                        current = c.publish()
                        if time.monotonic() >= metrics:
                            for s in symbols:
                                archive.add(s,c.last,"metrics",dict(asset=current["assets"][s],
                                    rss=current["rss"],cpu=current["cpu_percent"],bytes=archive.used))
                            metrics = time.monotonic()+60
                        report += max(1,int(time.monotonic()-report)+1)
                reason = "stop" if stop.exists() else "duration"
            finally:
                for task in tasks:
                    task.cancel()
                try:
                    if reason != "error":
                        c.advance()
                        for a in c.assets.values():
                            archive.add(a.symbol,c.last,"end",dict(reason=reason,counts=a.stats,
                                        peak_cpu=c.peak_cpu,peak_rss=c.peak_ram))
                finally:
                    await asyncio.gather(*tasks, return_exceptions=True)
    except OSError as exc:
        if exc.errno != errno.ENOSPC:
            reason = "error"
            raise
        reason = "disk_limit"
        print(f"Captura detenida: {exc}", file=sys.stderr)
    finally:
        state = c.publish(reason)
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
    parser.add_argument("action",choices=["start","stop","status","assets","errors","storage","quality","panel"])
    parser.add_argument("--base",type=Path,default=DEFAULT)
    parser.add_argument("--series",choices=["pilot","prospective"],default="pilot")
    parser.add_argument("--seconds",type=int,default=300,help="0 = hasta stop o límite")
    parser.add_argument("--mib",type=int,default=2048)
    parser.add_argument("--all",action="store_true",help="Incluir los tres contratos exploratorios")
    args = parser.parse_args()
    root = location(args.base/args.series)
    action = args.action
    if action == "start":
        if args.seconds < 0 or args.mib < 1:
            parser.error("Duración o cuota inválida")
        with exclusive(root):
            signal.signal(signal.SIGINT, lambda *_: (root/"stop").touch())
            result = asyncio.run(run(root,list(WIDTHS)[:5 if args.all else 2],
                                     args.seconds or float("inf"),args.mib*1024**2))
    elif action == "stop":
        (root/"stop").touch()
        return
    elif action == "storage":
        result = dict(root=str(root),bytes=usage(root),open_files=len(list(root.rglob("*.part"))))
    elif action == "quality":
        result = verify(root)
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
    if action == "start" and result["reason"] == "disk_limit":
        sys.exit(2)


if __name__ == "__main__":
    main()
