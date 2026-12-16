"""Una demo pública y acotada por confirmación. Sin servidor ni procesos externos."""
import asyncio
from copy import deepcopy
from pathlib import Path
import shutil
from threading import Event, Lock, Thread
import time
from uuid import uuid4

from research import live


FOLDER = "QuantTerminal-demo"
PROFILE = "RESEARCH"
LIMIT = 64 * live.MIB
RESERVE = 4096 * live.MIB
ACTIVE = ("starting", "running", "stopping")
BOOK_FIELDS = ("bid", "ask", "spread", "depth", "obi", "peaks")
LIVE_FIELDS = BOOK_FIELDS + ("oi", "buy", "sell", "cvd", "prints", "mark", "rate")


def _destination(directory, seconds):
    if type(seconds) is not int or seconds not in (30, 60):
        raise ValueError("Elegí una demo de 30 o 60 segundos.")
    if not isinstance(directory, Path) or not directory.is_absolute() or directory.drive.startswith("\\\\"):
        raise ValueError("Elegí una carpeta local existente.")
    if any(p.casefold() in ("prospective", "pilot", "2025", FOLDER.casefold())
           for p in directory.parts):
        raise ValueError("Elegí una carpeta fuera de las campañas, los pilotos y las reservas.")
    base = live.location(directory)
    folder = base / FOLDER
    if (base != directory or not base.is_dir() or live.location(folder) != folder
            or (folder.exists() and not folder.is_dir())):
        raise ValueError("Elegí una carpeta local existente sin redirecciones.")
    free = shutil.disk_usage(base).free
    if free < RESERVE + LIMIT:
        raise ValueError("Espacio insuficiente para la cuota de 64 MiB y la reserva de 4 GiB.")
    return folder, free


def _asset(symbol, info, row, updated):
    if not 0 <= updated - row.get("cut", 0) <= live.SECOND:
        row = {}
    latest = info.get("latest", {})
    routes = info.get("routes", [])
    synced = bool(info.get("synchronized") and "public" in routes
                  and 0 <= updated - latest.get("depthUpdate", 0) <= 2 * live.SECOND)
    book = row.get("book") or {}
    # Una resincronización puede preceder al siguiente corte del libro.
    if (not synced or book.get("local", 0) < latest.get("snapshot", 0)
            or not 0 <= updated - book.get("local", 0) <= 2 * live.SECOND):
        book = {}
    depth = book.get("depth")
    flow = row if "market" in routes else {}
    mark = flow if (flow.get("mark_us") == latest.get("markPriceUpdate")
                    and 0 <= updated - (flow.get("mark_us") or 0) <= 2 * live.SECOND) else {}
    return dict(symbol=symbol, synced=synced, routes=routes, counts=dict(info.get("counts", {})),
                latest=dict(latest), messages_s=info.get("messages_s", 0),
                mean_lag_ms=info.get("mean_lag_ms"), max_lag_ms=info.get("max_lag_ms"),
                resyncs=info.get("resyncs", 0), missing_seconds=info.get("missing_seconds", 0),
                cut=row.get("cut"), local_us=book.get("local"), exchange_us=book.get("exchange"),
                bid=book.get("bid"), ask=book.get("ask"), spread=book.get("spread"),
                bilateral=bool(depth and len(depth) > 1 and depth[1] and None not in depth[1]),
                depth=depth, obi=book.get("obi"),
                oi=row.get("oi"), buy=flow.get("buy"), sell=flow.get("sell"), cvd=flow.get("cvd"),
                prints=flow.get("prints"), peaks=book.get("peaks"), mark=mark.get("mark"),
                rate=mark.get("rate"), mark_us=mark.get("mark_us"),
                mark_exchange_us=mark.get("mark_exchange_us"))


def _summary(state, rows):
    updated = state.get("updated_us", 0)
    clock = state.get("clock")
    clock_ok = None if not clock else (
        clock["ok"] and 0 <= updated - clock["received_us"] <= 310 * live.SECOND)
    assets = [_asset(s, state.get("assets", {}).get(s, {}), rows.get(s) or {}, updated)
              for s in live.SYMBOLS]
    return dict(assets=assets, received=sum(a["counts"].get("messages", 0) for a in assets),
                bytes=state.get("bytes", 0), session=state.get("session"),
                started_us=state.get("started_us"), updated_us=state.get("updated_us"),
                monotonic_us=state.get("monotonic_us"), clock=clock, clock_ok=clock_ok,
                errors=state.get("errors", []), reason=state.get("reason"), stale=False)


class Monitor:
    def __init__(self):
        self._lock = Lock()
        self._stop = Event()
        self._worker = self._plan = None
        self._closed = False
        self._status = dict(_summary({}, {}), state="idle", message="Sin captura activa.",
                            seconds=0, elapsed=0, path=None, free=None, profile=PROFILE,
                            symbols=list(live.SYMBOLS), limit=LIMIT, reserve=RESERVE, history=[])

    def _require_idle(self):
        if self._closed:
            raise ValueError("El monitor está cerrado.")
        if self._status["state"] in ACTIVE:
            raise ValueError("Ya hay una demo en curso.")

    def preview(self, directory: Path, seconds: int) -> dict:
        with self._lock:
            self._require_idle()
            self._plan = None
            folder, free = _destination(directory, seconds)
            root = folder / uuid4().hex
            self._plan = (root, seconds)
            return dict(path=str(root), seconds=seconds, free=free, profile=PROFILE,
                        symbols=list(live.SYMBOLS), limit=LIMIT, reserve=RESERVE)

    def start(self, directory: Path, seconds: int) -> dict:
        with self._lock:
            self._require_idle()
            plan, self._plan = self._plan, None
            if not plan or plan[0].parent.parent != directory or plan[1] != seconds:
                raise ValueError("Revisá la vista previa antes de iniciar la demo.")
            root, _ = plan
            folder, free = _destination(directory, seconds)
            if root.parent != folder or root.exists():
                raise ValueError("La carpeta de la demo cambió o ya existe.")
            root.mkdir(parents=True, exist_ok=False)
            self._status.update(_summary({}, {}), state="starting", message="Preparando la demo.",
                                path=str(root), free=free, seconds=seconds, elapsed=0)
            self._stop.clear()
            self._started = time.monotonic()
            self._worker = Thread(target=self._capture, args=(root, seconds),
                                  name="QuantTerminal-demo", daemon=False)
            try:
                self._worker.start()
            except RuntimeError as exc:
                self._worker = None
                self._status.update(state="error", reason="error",
                                    message=f"No se pudo iniciar la demo ({exc}).")
            return deepcopy(self._status)

    def _publish(self, state, rows):
        summary = _summary(state, rows)
        summary["free"] = shutil.disk_usage(self._status["path"]).free
        with self._lock:
            self._status.update(summary)
            if not self._stop.is_set():
                self._status.update(state="running", message="Recibiendo datos públicos.")

    def _capture(self, root, seconds):
        result = {}
        try:
            with live.exclusive(root):
                final = asyncio.run(live.run(root, live.SYMBOLS, seconds, LIMIT, PROFILE, RESERVE,
                                             stop_event=self._stop, on_state=self._publish))
            result = _summary(final, {})
            result.update(bytes=live.usage(root), free=shutil.disk_usage(root).free)
            if final["reason"] == "disk_limit":
                result.update(state="error", message="Se alcanzó la cuota o la reserva de disco.")
            elif final["reason"] in ("stop", "duration"):
                message = "Demo detenida." if final["reason"] == "stop" else "Duración cumplida."
                if not result["received"]:
                    message += " Sin mensajes de mercado."
                result.update(state="stopped", message=message + " Archivos cerrados.")
            else:
                result.update(state="error", message="El colector terminó con un error.")
        except (Exception, SystemExit, asyncio.CancelledError) as exc:
            detail = str(exc) or type(exc).__name__
            result.update(state="error", reason="error", message=f"No se pudo completar la demo ({detail}).")
        with self._lock:
            self._status.update(result, elapsed=round(time.monotonic() - self._started, 2))
            history = self._status["history"]
            history.insert(0, {k: self._status[k] for k in (
                "session", "path", "state", "message", "seconds", "elapsed", "received",
                "bytes", "updated_us", "reason")})
            del history[5:]

    def status(self) -> dict:
        with self._lock:
            result = deepcopy(self._status)
            if result["state"] in ACTIVE:
                result["elapsed"] = round(time.monotonic() - self._started, 2)
        if result["state"] == "running":
            now = live.now()
            result["checked_us"] = now
            for asset in result["assets"]:
                exchange = asset["exchange_us"]
                if (not 0 <= now - asset["latest"].get("depthUpdate", 0) <= 2 * live.SECOND
                        or (exchange is not None and not 0 <= now - exchange <= 2 * live.SECOND)):
                    asset.update(dict.fromkeys(BOOK_FIELDS), synced=False, bilateral=False)
            if now < result["updated_us"]:
                result.update(stale=True, clock_ok=False, message="Reloj anterior al último corte del colector.")
            elif now - result["updated_us"] > 5 * live.SECOND:
                result.update(stale=True, clock_ok=None, message="Sin actualización reciente del colector.")
            elif result["clock_ok"] is False:
                result["message"] = "Reloj fuera de tolerancia."
            elif result["clock_ok"] is None:
                result["message"] = "Reloj sin verificar."
            elif not all(a["synced"] for a in result["assets"]):
                result["message"] = "Falta sincronización L2 en uno o ambos contratos."
        if result["state"] != "running" or result["stale"]:
            for asset in result["assets"]:
                asset.update(dict.fromkeys(LIVE_FIELDS), synced=False, bilateral=False, routes=[])
        return result

    def stop(self) -> dict:
        with self._lock:
            self._plan = None
            if self._status["state"] in ACTIVE:
                self._stop.set()
                self._status.update(state="stopping", message="Cerrando archivos de la demo.")
        return self.status()

    def close(self) -> None:
        with self._lock:
            self._closed = True
        self.stop()
        if self._worker:
            self._worker.join()
