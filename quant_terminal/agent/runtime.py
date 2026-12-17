"""Un único reloj por ventana, fuera del hilo de WebView2."""
import json
import shutil
import sqlite3
from threading import Condition, Thread
from time import monotonic

from .execution import BOUNDS, REASONS, Settings
from .journal import TradeJournal
from .market import ASSETS, UNITS, WIDTHS, ms, observe
from .models import MODELS, fit_model
from .session import Session, prepare

RESERVE = 512 * 2**20
BUDGET = 256 * 2**20


def _selection(p):
    asset, interval = p.get("asset", "BTC"), p.get("interval", "1m")
    if asset not in ASSETS or interval not in WIDTHS:
        raise ValueError("Activo o temporalidad no disponible.")
    return asset, interval


def _preview(cfg, asset, interval):
    _, scanner = prepare(cfg)
    return dict(state="idle", config=cfg.export(), seq=0, time=ms(scanner.at),
                bars=scanner.bars(asset, interval), sparks=_sparks(scanner),
                contexts={a: c.snapshot() for a, c in scanner.contexts.items()})


def _sparks(scanner, through=None):
    return {a: [r["c"] for r in scanner.bars(a, through=through)[-24:]] for a in ASSETS}


class AgentRuntime:
    def __init__(self, root, monitor):
        self.root, self.monitor = root, monitor
        self.cv = Condition()
        self._store = self.session = self.worker = None
        self.closed = False
        self.warning = ""
        self.elapsed = self.started = 0

    @property
    def journal(self):
        with self.cv:
            if self.closed:
                raise ValueError("Ventana cerrada.")
            if self._store is None:
                self._store = TradeJournal(self.root)
            return self._store

    @property
    def active(self):
        with self.cv:
            return bool(self.session and self.session.state in ("running", "paused"))

    def _freeze(self):
        if self.started:
            self.elapsed += monotonic()-self.started
            self.started = 0

    def _failure(self, exc):
        self._freeze()
        self.session.state = "error"
        if isinstance(exc, (OSError, sqlite3.Error)):
            self.warning = "No se pudo guardar el diario. Revisá el espacio y los permisos."
        else:
            self.warning = f"Se interrumpió el motor ({type(exc).__name__}). Se conserva el último corte."

    def _run(self, s):
        delay = 1/s.cfg.speed
        due = monotonic()+delay
        with self.cv:
            while not self.closed and self.session is s:
                if s.state == "paused":
                    self.cv.wait()
                    due = monotonic()+delay
                    continue
                if s.state != "running":
                    break
                if self.cv.wait(max(.001, due-monotonic())):
                    due = monotonic()+delay
                    continue
                if self.closed or self.session is not s or s.state != "running":
                    # La pausa puede tomar el bloqueo mientras vence el plazo del reloj.
                    continue
                due = monotonic()+delay
                try:
                    if s.bytes >= BUDGET or (s.seq % 30 == 0 and shutil.disk_usage(self.root).free < RESERVE):
                        self.warning = "Se alcanzó el límite del diario o la reserva de disco. Sesión detenida."
                        s.stop()
                    else:
                        s.step()
                    if s.state != "running":
                        self._freeze()
                    if s.state == "error":
                        self.warning = "Datos inválidos. Consultá el último corte confirmado."
                except Exception as exc:
                    self._failure(exc)

    def _start(self, mode, config):
        if mode != "demo":
            raise ValueError("Solo la demostración sintética admite posiciones. Paper Trading pendiente de habilitación científica.")
        cfg = Settings.parse(config)
        with self.cv:
            if self.closed or self.active:
                raise ValueError("Ya hay una sesión en curso o la ventana está cerrada.")
            self.root.mkdir(exist_ok=True, parents=True)
            if shutil.disk_usage(self.root).free < RESERVE:
                raise ValueError("Se necesitan 512 MiB libres para iniciar el diario.")
            s = Session(self.journal, cfg)
            self.session, self.warning = s, ""
            self.started, self.elapsed = monotonic(), 0
            self.worker = Thread(target=self._run, args=(s,), name="QuantTerminal-agent", daemon=False)
            try:
                self.worker.start()
            except RuntimeError as exc:
                self.worker = None
                self._failure(exc)
            return self._state({})

    def _control(self, command):
        with self.cv:
            if not self.active:
                raise ValueError("No hay una sesión activa.")
            try:
                if command == "stop":
                    self.session.stop()
                    self._freeze()
                elif command == "pause":
                    self.session.pause()
                    self._freeze()
                else:
                    self.session.resume()
                    self.started = monotonic()
            except (OSError, sqlite3.Error) as exc:
                self._failure(exc)
            self.cv.notify_all()
            return self._state({})

    def _state(self, p):
        asset, interval = _selection(p)
        with self.cv:
            s = self.session
            if s is None:
                return dict(state="idle", config=Settings().export())
            elapsed = self.elapsed+(monotonic()-self.started if self.started else 0)
            frame = s.last
            revision = f"{s.id}/{frame['seq']}/{asset}/{interval}/{s.state}"
            if p.get("since") == revision:
                return dict(unchanged=True, elapsed=elapsed, revision=revision)
            keys = ("seq", "time", "account", "contexts", "positions", "pending", "stats", "problem")
            result = {key: frame[key] for key in keys}
            # Si SQLite rechazó el minuto, el scanner en memoria puede estar un paso por delante.
            through = frame["time"] if s.state == "error" else None
            curve = list(s.analytics.curve)
            last = [frame["time"], float(frame["account"]["equity"]), float(frame["account"]["drawdown"])]
            if curve[-1] != last:
                curve.append(last)
            return result | dict(id=s.id, revision=revision, state=s.state, config=s.cfg.export(),
                                 elapsed=elapsed, warning=self.warning, bytes=s.bytes,
                                 events=list(s.recent)[:40], trades=list(s.closed)[:20],
                                 markers=[m for m in s.markers if m["asset"] == asset],
                                 bars=s.scanner.bars(asset, interval, through), sparks=_sparks(s.scanner, through),
                                 curve=curve)

    def _archive(self, sid, asset):
        seal = self.journal.verify(sid)
        first, last = self.journal.read(sid, 0), self.journal.read(sid, seal["frames"]-1)
        trades = self.journal.page(sid, "trades")["rows"]
        return last | dict(id=sid, config=first["config"], model=first["model"], created=first["created"],
                           bars=self.journal.bars(sid, asset, last["seq"]), trades=trades,
                           curve=self.journal.curve(sid, last["seq"]), archive=True, seal=seal)

    def request(self, command, p):
        # Conservar Decimal hasta cruzar la frontera de presentación.
        result = self._dispatch(command, p)
        return json.loads(json.dumps(result, default=float, allow_nan=False))

    def _dispatch(self, command, p):
        if command == "setup" and not p:
            return dict(defaults=Settings().export(), units=UNITS, reasons=REASONS,
                        bounds=BOUNDS, models={k: v.name for k, v in MODELS.items()})
        if command == "state" and p.keys() <= {"asset", "interval", "since"}:
            return self._state(p)
        if command == "status" and not p:
            with self.cv:
                s = self.session
                if s is None:
                    return dict(state="idle")
                return dict(state=s.state, problem=s.problem, positions=len(s.last["positions"]),
                            drawdown=s.last["account"]["drawdown"])
        if command == "observe" and not p:
            monitor = self.monitor.status()
            return dict(rows=observe(monitor), state=monitor["state"], message=monitor["message"],
                        session=monitor["session"], elapsed=monitor["elapsed"], seconds=monitor["seconds"])
        if command == "preview" and p.keys() <= {"config", "asset", "interval"}:
            return _preview(Settings.parse(p["config"]), *_selection(p))
        if command == "start" and p.keys() == {"mode", "config"}:
            return self._start(p["mode"], p["config"])
        if command in ("stop", "pause", "resume") and not p:
            return self._control(command)
        if command == "validation" and not p:
            return fit_model()
        if command == "sessions" and p.keys() <= {"offset"}:
            if not (self.root/"agent.sqlite3").exists():
                return []
            current = self.session.id if self.active else None
            return self.journal.sessions(current, p.get("offset", 0))
        if command == "archive" and p.keys() == {"id", "asset"}:
            return self._archive(p["id"], _selection(p)[0])
        if command == "page" and p.keys() <= {"id", "kind", "before"}:
            return self.journal.page(p["id"], p["kind"], p.get("before"))
        if command == "detail" and p.keys() == {"id", "seq", "index", "trade"}:
            return self.journal.detail(p["id"], p["seq"], p["index"], p["trade"])
        if command == "export" and p.keys() == {"id", "format"}:
            return str(self.journal.export(p["id"], p["format"]))
        if command == "verify" and p.keys() == {"id"}:
            return self.journal.verify(p["id"])
        raise ValueError("Acción no disponible para el agente.")

    def close(self):
        with self.cv:
            if self.closed:
                return
            self.closed = True
            try:
                if self.active:
                    self.session.stop()
            except Exception as exc:
                self._failure(exc)
            self.cv.notify_all()
        if self.worker:
            self.worker.join()
        if self._store:
            self._store.close()
