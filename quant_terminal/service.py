"""Frontera entre la ventana y Python. El cliente envía identificadores, nunca rutas."""
import json
import math
import os
import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import BoundedSemaphore, RLock

from quant_backtest import __version__
from . import demo, flow, library, market
from .monitor import Monitor
from .agent.runtime import AgentRuntime
from .discovery.adaptive.runtime import Night
from .discovery.alpha.runtime import Alpha
from .discovery.multi.runtime import Multi
from .discovery.runtime import DiscoveryRuntime
from .discovery.journal import Limit

ASSETS = ["BTC", "ETH", "NEAR", "AVAX", "LINK"]
LAYERS = ["v", "ema", "vwap", "oi", "funding", "cvd", "delta"]
OPTIONS = {"theme": ["dark", "light"], "mode": ["simple", "advanced"],
           "units": ["full", "compact"], "seconds": [30, 60],
           "interval": ["1m", "5m", "15m", "1h", "4h", "1d"]}
DEFAULTS = {key: values[0] for key, values in OPTIONS.items()} | dict(
    favorites=ASSETS, layers=["v"], interval="1h", motion=True, contrast=False, large=False, welcomed=False)
HEAVY = {"lab_cli", "lab_options", "lab_history", "lab_start", "lab_resume", "lab_report", "lab_results",
         "lab_detail", "lab_candles", "lab_packet", "lab_export", "lab_replay", "lab_connection", "lab_library", "market", "latest", "datasets", "verify", "book", "footprint", "simulate", "document", "library",
         "agent_verify", "agent_export", "agent_archive", "agent_detail",
         "discovery_verify", "discovery_export", "discovery_detail", "discovery_history",
         "discovery_window", "discovery_decisions", "discovery_decision", "discovery_funded", "discovery_study",
         "night_check", "night_verify", "night_export", "night_history", "night_report", "night_repeat",
         "multi_check", "multi_verify", "multi_history", "multi_start", "multi_resume", "multi_repeat",
         "multi_export", "multi_report", "multi_trade", "multi_trials",
         "cal_check", "cal_start", "cal_resume", "cal_audit", "cal_verify", "cal_history",
         "cal_report", "cal_inspect", "cal_export", "cal_archive", "cal_pilot", "cal_example", "cal_share",
         "alpha_check", "alpha_start", "alpha_verify", "alpha_export", "alpha_history", "alpha_report",
         "alpha_repeat", "alpha_resume", "alpha_window", "alpha_decision", "alpha_decisions", "alpha_funded", "alpha_trials",
         "night_resume", "night_samples", "night_window", "night_decision", "night_decisions", "night_funded"}


def discover(base: Path):
    for folder in [base, *base.parents[:2]]:
        if (folder / "pyproject.toml").is_file() and (folder / "results").is_dir():
            return folder
    return base


def _settings(patch):
    for key, value in patch.items():
        if key in ("favorites", "layers"):
            choices = ASSETS if key == "favorites" else LAYERS
            if (type(value) is list and all(v in choices for v in value) and len(set(value)) == len(value)):
                continue
        elif key in OPTIONS:
            if type(value) is type(DEFAULTS[key]) and value in OPTIONS[key]:
                continue
        elif key in DEFAULTS and type(value) is bool:
            continue
        raise ValueError("Revisá las preferencias seleccionadas.")
    return DEFAULTS | patch


def _folder(key, value):
    path = Path(value)
    if (key not in {"project", "local", "external", "storage"} or not path.is_absolute()
            or path.anchor.startswith("\\\\") or "2025" in path.parts or path.resolve() != path):
        raise ValueError("Elegí una carpeta local sin enlaces y fuera de la reserva.")
    if key == "storage":
        from research.live_store import location
        location(path)
    return path


def _recent(row):
    return (isinstance(row, dict) and set(row) == {"t", "dataset", "strategy", "net"}
            and row["dataset"] in demo.EXAMPLES and row["strategy"] in demo.LIBRARY
            and type(row["t"]) is int and 0 < row["t"] < 10**13
            and type(row["net"]) in (int, float) and math.isfinite(row["net"]))


class Terminal:
    def __init__(self, resources: Path, config: Path, *, choose=None, monitor=None):
        self.resources, self.config, self.choose = resources, config, choose
        base = Path(sys.executable).parent if getattr(sys, "frozen", False) else resources
        external = Path.home() / "QuantBacktest"
        local = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "QuantBacktest"
        self.defaults = dict(project=discover(base), local=local, external=external,
                             storage=external if external.is_dir() else Path.home())
        self.monitor = monitor or Monitor()
        self.agent = AgentRuntime(config.parent / "agente", self.monitor)
        self.discovery = DiscoveryRuntime(config.parent / "discovery")
        self.night = Night(self.discovery.root)
        self.alpha = Alpha(self.discovery.root)
        self.multi = Multi(self.discovery.root)
        self._cal = self._lab = None
        self._lock = RLock()
        self._workers = BoundedSemaphore(2)
        self._closed = False
        self._warning = ""
        self.prefs = DEFAULTS.copy()
        self.directories = {}
        self.recent = []
        try:
            if config.is_file() and config.stat().st_size <= 32768:
                data = json.loads(config.read_text(encoding="utf8"))
                prefs = _settings(data["prefs"])
                paths = {k: _folder(k, v) for k, v in data["folders"].items()}
                recent = [row for row in data["recent"][:3] if _recent(row)]
                self.prefs, self.directories, self.recent = prefs, paths, recent
        except (OSError, ValueError, TypeError, KeyError, RuntimeError, AttributeError, OverflowError):
            self._warning = "No se pudieron cargar las preferencias. Se usaron los valores iniciales."

    def _save(self, prefs, directories, recent):
        with self._lock:
            folder = self.config.parent
            folder.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile("w", encoding="utf8", dir=folder, suffix=".tmp", delete=False) as tmp:
                json.dump(dict(prefs=prefs, folders=directories, recent=recent), tmp, default=str, allow_nan=False)
            path = Path(tmp.name)
            try:
                path.replace(self.config)
            finally:
                path.unlink(missing_ok=True)
            self.prefs, self.directories, self.recent = prefs, directories, recent
            self._warning = ""
            return self._boot()

    def _boot(self):
        with self._lock:
            return dict(version=__version__, prefs=self.prefs, recent=self.recent, warning=self._warning,
                        alpha=sys.argv[1:]==["--alpha"], researcher=sys.argv[1:]==["--research"],
                        folders={k: str(v) for k, v in (self.defaults | self.directories).items()},
                        strategies=demo.strategies())

    def _choose(self, key):
        if not self.choose or key not in self.defaults:
            raise ValueError("Opción de carpeta desconocida.")
        value = self.choose(key)
        if not value:
            return self._boot()
        path = _folder(key, value)
        if not path.is_dir():
            raise ValueError("La carpeta no existe.")
        expected = {"project": ("results", "market-data", "docs"), "local": ("um-0150", "oi-0220"),
                    "external": ("L2-0170",)}
        if key in expected and not any((path / child).is_dir() for child in expected[key]):
            raise ValueError("Buscá la carpeta que contiene " + " o ".join(expected[key]) + ".")
        if key == "storage":
            self.monitor.preview(path, self.prefs["seconds"])
            self.monitor.stop()
        with self._lock:
            return self._save(self.prefs, self.directories | {key: path}, self.recent)

    def _simulate(self, **parameters):
        result = demo.simulate(self.resources, **parameters)
        row = dict(t=int(datetime.now(UTC).timestamp() * 1000), dataset=parameters["dataset"],
                   strategy=parameters["strategy"], net=result["metrics"]["net_pnl"])
        with self._lock:
            try:
                self._save(self.prefs, self.directories, [row, *self.recent[:2]])
            except OSError:
                result["warning"] = "Se completó la simulación pero no se pudo guardar en el historial."
            return result | {"recent": self.recent}

    @property
    def cal(self):
        with self._lock:
            if self._cal is None:
                from .discovery.diagnosis.runtime import Diagnosis
                self._cal = Diagnosis(self.discovery.root)
            return self._cal

    @property
    def lab(self):
        with self._lock:
            if self._lab is None:
                from .discovery.lab.runtime import Lab
                self._lab = Lab(self.discovery.root)
            return self._lab

    def _dispatch(self, action, p):
        if action.startswith("lab_"):
            return self.lab.request(action[4:], p)
        if action.startswith("agent_"):
            return self.agent.request(action[6:], p)
        if action.startswith("night_"):
            return self.night.request(action[6:], p)
        if action.startswith("alpha_"):
            return self.alpha.request(action[6:], p)
        if action.startswith("multi_"):
            return self.multi.request(action[6:], p)
        if action.startswith("cal_"):
            return self.cal.request(action[4:], p)
        with self._lock:
            paths = self.defaults | self.directories
            if action == "save":
                return self._save(_settings(self.prefs | p), self.directories, self.recent)
            if action == "reset" and not p:
                return self._save(DEFAULTS.copy(), {}, [])
        root, local, external = paths["project"], paths["local"], paths["external"]
        if action.startswith("discovery_"):
            return self.discovery.request(action[10:], p, root)
        if not p:
            if action == "boot":
                return self._boot()
            if action == "status":
                return self.monitor.status()
            if action == "stop":
                return self.monitor.stop()
            if action == "latest":
                return market.latest(root, local=local)
            if action == "library":
                return library.index(library.archive(self.resources))
            if action == "datasets":
                from . import spot
                return (market.inventory(root, local=local) + flow.inventory(root, external)
                        + demo.inventory(self.resources) + spot.inventory(root))
        if action == "choose" and p.keys() == {"key"}:
            return self._choose(p["key"])
        if action in ("preview", "capture") and p.keys() == {"seconds"}:
            fn = self.monitor.preview if action == "preview" else self.monitor.start
            return fn(paths["storage"], p["seconds"])
        if action == "market" and p.keys() <= {"asset", "date", "interval", "demo", "causal", "timestamp_ms"}:
            args = p.copy()
            synthetic = args.pop("demo", False)
            if type(synthetic) is bool and type(args.get("causal", False)) is bool:
                if synthetic:
                    return demo.read(self.resources, **args)
                return market.read(root, local=local, **args)
        if action == "book" and p.keys() == {"asset"}:
            return flow.book(external, p["asset"])
        if action == "footprint" and p.keys() == {"asset", "date", "minute", "width"}:
            return flow.footprint(root, **p)
        if action == "simulate" and p.keys() == {
                "dataset", "strategy", "capital", "position", "entry", "exit", "slippage", "params"}:
            return self._simulate(**p)
        if p.keys() == {"id"} and isinstance(p["id"], str):
            key = p["id"]
            if action == "document":
                return library.document(library.archive(self.resources), root, key)
            if action == "verify":
                if key in ("book", "footprint"):
                    return flow.verify(root, external, key)
                if key.startswith("spot-"):
                    from . import spot
                    return spot.verify(root, key)
                if key in ("demo-BTC", "demo-ETH"):
                    row = next(r for r in demo.inventory(self.resources) if r["id"] == key)
                    if not row["available"]:
                        raise ValueError(row["missing"])
                    return row
                return market.verify(root, key, local=local)
        raise ValueError("Acción no disponible o datos incompletos.")

    def call(self, action, payload):
        try:
            if (self._closed or not isinstance(action, str) or type(payload) is not dict
                    or len(json.dumps(payload, allow_nan=False)) > (800000 if action.startswith("lab_") else 4096)):
                raise ValueError("Solicitud inválida o ventana cerrada.")
            if action in HEAVY:
                with self._workers:
                    if self._closed:
                        raise ValueError("Ventana cerrada.")
                    data = self._dispatch(action, payload)
            else:
                data = self._dispatch(action, payload)
            return {"ok": True, "data": data}
        except (ValueError, Limit) as exc:
            return {"ok": False, "error": str(exc)[:350]}
        except sqlite3.Error:
            return {"ok": False, "error": "No se pudo acceder al diario local. Revisá el disco y los permisos."}
        except OSError:
            return {"ok": False, "error": "No se pudo acceder al archivo. Revisá la carpeta y los permisos."}
        except (KeyError, TypeError, ArithmeticError, AttributeError, RuntimeError):
            return {"ok": False, "error": "No se pudo completar la consulta. Revisá los valores y la cobertura."}

    def close(self):
        self._closed = True
        if self._lab is not None:
            self._lab.close()
        self.discovery.close()
        self.agent.close()
        self.monitor.close()
        # Liberar los eventos antes de que WebView2 y Python.NET desmonten la ventana.
        for runtime in (self.multi,self.alpha,self._cal):
            if runtime is not None:
                with runtime._lock:
                    runtime._cached = None
