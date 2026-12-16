"""Ciclo causal del agente. Las propuestas nunca reciben ni modifican la cuenta."""
from collections import deque
from copy import deepcopy
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from decimal import localcontext
from math import isfinite
from uuid import uuid4

from quant_backtest.execution import ACCOUNTING_CONTEXT

from .analytics import PerformanceAnalytics
from .execution import PaperExecutionEngine, REASONS, RiskManager, VirtualPortfolio
from .market import ASSETS, MINUTE, UNITS, MarketDataProvider, MarketScanner, Opening, ms, validate_opening
from .models import MODELS, Proposal, fit_model, probability

WARMUP = 72
DIRECTIONS = {"ENTER_LONG": 1, "ENTER_SHORT": -1}


@dataclass(frozen=True, slots=True)
class Pending:
    seq: int
    due: datetime
    trade: str
    proposal: Proposal


def _valid(proposal, ctx, cfg):
    if (not isinstance(proposal, Proposal) or not isinstance(proposal.reason, str)
            or not 0 < len(proposal.reason.strip()) <= 350 or type(proposal.action) is not str
            or proposal.action not in (*DIRECTIONS, "WAIT", "WATCH")):
        return False
    v, p = ctx.values, proposal.prediction
    if cfg.model == "rules":
        return p is None and proposal.action == MODELS[cfg.model]().decide(ctx).action
    cls = MODELS[cfg.model]
    if (type(p) is not dict or set(p) != {"model", "version", "scope", "event", "inputs", "probability"}
            or p.get("model") != cls.name or p.get("version") != cls.version
            or p.get("scope") != "synthetic" or p.get("event") != "close[t+1] > close[t]"
            or p.get("inputs") != {k: float(v[k]) for k in ("change", "momentum")}):
        return False
    prob = p.get("probability")
    if (type(prob) is not float or not isfinite(prob) or not 0 <= prob <= 1
            or prob != probability(fit_model()["weights"], p["inputs"])):
        return False
    expected = "ENTER_LONG" if prob >= .65 else "ENTER_SHORT" if prob <= .35 else "WAIT"
    return proposal.action == expected


def prepare(settings):
    provider = MarketDataProvider(settings.seed, settings.scenario, settings.spread)
    scanner = MarketScanner()
    for _ in range(WARMUP):
        scanner.update(provider.next(), provider.time)
    return provider, scanner


class Session:
    def __init__(self, journal, settings):
        self.journal, self.cfg = journal, settings
        self.id = uuid4().hex
        self.provider, self.scanner = prepare(settings)
        self.model = MODELS[settings.model]()
        self.portfolio = VirtualPortfolio(settings)
        self.broker = PaperExecutionEngine(settings)
        self.risk = RiskManager(settings)
        self.analytics = PerformanceAnalytics(settings.capital)
        self.pending = {}
        self.state = "running"
        self.problem = None
        self.errors = self.seq = self.bytes = 0
        self.recent, self.closed, self.markers = deque(maxlen=80), deque(maxlen=40), deque(maxlen=500)
        self.events, self.trades = [], []
        self._event("WAIT", "start", f"Sesión iniciada. Se prepararon {WARMUP} minutos sintéticos por activo.")
        self._commit("start", created=ms(datetime.now(UTC)), config=settings.export(), units=UNITS,
                     model=dict(name=self.model.name, version=self.model.version, scope="synthetic",
                                validation=fit_model() if settings.model == "logistic" else None),
                     warmup={a: self.scanner.bars(a) for a in ASSETS})

    def _event(self, action, phase, reason, asset=None, *, at=None, **extra):
        event = dict(seq=self.seq, index=len(self.events), time=ms(at or self.scanner.at),
                     asset=asset, action=action, phase=phase, reason=reason, **extra)
        self.events.append(event)
        if action == "REJECT":
            self.analytics.rejections[extra["code"]] += 1
        return event

    def _reject(self, code, asset=None, **extra):
        self._event("REJECT", "reject", REASONS[code], asset, code=code, **extra)

    def _commit(self, kind, **meta):
        at = self.scanner.at
        acct = self.portfolio.record(at)
        frame = dict(seq=self.seq, kind=kind, state=self.state, problem=self.problem, time=ms(at),
                     events=self.events, trades=self.trades, account=acct, stats=self.analytics.summary(),
                     contexts={s: ctx.snapshot() for s, ctx in self.scanner.contexts.items()},
                     positions=[p.row(at) for p in self.portfolio.positions.values()],
                     pending=list(self.pending), **meta)
        try:
            self.bytes += self.journal.append(self.id, frame)
        except Exception:
            # El motor mutado se descarta. Solo se puede consultar el último corte confirmado.
            self.state = "error"
            raise
        self.analytics.point(self.seq, frame["time"], acct)
        self.recent.extendleft(self.events)
        self.closed.extendleft(t | dict(seq=self.seq, index=i) for i, t in enumerate(self.trades))
        self.markers.extend({k: e[k] for k in ("asset", "action", "time", "price", "trade", "seq", "index")}
                            for e in self.events if e["phase"] in ("fill", "exit"))
        self.last = frame
        self.seq += 1
        self.events, self.trades = [], []
        return frame

    def _check(self, op, action):
        size = min(self.cfg.capital, self.portfolio.snapshot()["equity"])*self.cfg.size/100
        est = self.broker.estimate(op, DIRECTIONS[action], size)
        return est, self.risk.reject(self.portfolio, op, est)

    def _attempt(self, op):
        order = self.pending.get(op.asset)
        if not order or order.due > op.time:
            return
        del self.pending[op.asset]
        proposal = order.proposal
        est, code = self._check(op, proposal.action)
        fields = dict(at=op.time, trade=order.trade, signal=order.seq, estimate=est)
        if code or op.time != order.due:
            self._reject(code or "data", op.asset, **fields)
            return
        position = self.broker.enter(op, est, order.trade, proposal.reason, order.seq)
        self.portfolio.positions[op.asset] = position
        self._event(proposal.action, "fill", "Entrada virtual ejecutada en la apertura con costos.",
                    op.asset, price=est["entry"], **fields)

    def _exit(self, p, at, reference, reason):
        if abs(p.leg.quantity)*reference > p.liquidity:
            p.pending_exit = reason
            self._reject("invalidated", p.asset, at=at, trade=p.id, signal=p.signal)
            return False
        trade = self.portfolio.exit(p.asset, at, reference, reason)
        self.analytics.trade(trade)
        self.trades.append(trade)
        self._event("EXIT", "exit", REASONS[reason], p.asset, at=at, price=trade["exit"],
                    trade=p.id, code=reason, signal=p.signal, net=trade["net"])
        return True

    def _manage(self, q):
        p = self.portfolio.positions.get(q.asset)
        if not p:
            return
        p.mark = q.bar.close
        trigger = None if p.pending_exit else p.trigger(q.bar)
        if trigger and self._exit(p, q.available, *trigger):
            return
        funding = p.fund(q.available)
        if funding:
            self._event("HOLD", "funding", "Se registró la financiación sintética del intervalo.",
                        q.asset, funding=funding, trade=p.id)
        if not trigger and not p.pending_exit and q.available-p.opened >= self.cfg.duration*MINUTE:
            self._exit(p, q.available, p.mark, "time")

    def _analyze(self, ctx):
        asset = ctx.asset
        if asset in self.portfolio.positions:
            p = self.portfolio.positions[asset]
            reason = ("Se volverá a intentar el cierre por falta de liquidez." if p.pending_exit else
                      "La posición sigue entre los límites de protección y dentro del plazo.")
            self._event("HOLD", "manage", reason, asset, trade=p.id)
            return True
        if asset in self.pending:
            self._event("WATCH", "latency", "Esperando la apertura prevista por la latencia.",
                        asset, trade=self.pending[asset].trade)
            return True
        try:
            proposal = self.model.decide(replace(ctx, frames=deepcopy(ctx.frames)))
            valid = _valid(proposal, ctx, self.cfg)
        except Exception:
            valid = False
        if not valid:
            self._reject("model", asset)
            return False
        extra = dict(prediction=proposal.prediction)
        if proposal.action in DIRECTIONS:
            v = ctx.values
            op = Opening(asset, ctx.at, v["price"], v["spread"], v["liquidity"])
            est, code = self._check(op, proposal.action)
            extra.update(estimate=est, detected=proposal.reason)
            if code:
                self._reject(code, asset, **extra)
                return True
            trade = f"{asset}-{self.seq}"
            self.pending[asset] = Pending(self.seq, ctx.at+self.cfg.latency*MINUTE, trade, proposal)
            extra["trade"] = trade
        self._event(proposal.action, "signal", proposal.reason, asset, **extra)
        return True

    def _cancel(self):
        for asset, order in self.pending.items():
            self._reject("cancel", asset, trade=order.trade, signal=order.seq)
        self.pending.clear()

    def _technical(self, code):
        self.errors += 1
        self._cancel()
        self.problem = code
        if self.errors >= self.cfg.errors:
            self.state = "paused"
            self._event("PAUSE", "control", "Pausa técnica. "+REASONS[code], code=code)

    def _invalid_close(self):
        # La apertura y el cierre componen una transacción. Descartar todo el minuto incompleto.
        self.state, self.problem = "error", "data"
        self.events, self.trades = [], []
        self._reject("data")
        self._event("PAUSE", "control", "Corte incompleto. Se conserva la última cuenta confirmada.")
        stats = deepcopy(self.last["stats"])
        counts = stats["rejections"]
        counts["data"] = counts.get("data", 0)+1
        frame = self.last | dict(seq=self.seq, kind="error", state="error", problem="data",
                                 events=self.events, trades=[], stats=stats, pending=[])
        self.journal.append(self.id, frame)
        self.last = frame
        self.recent.extendleft(self.events)
        return frame

    def step(self):
        if self.state != "running":
            raise ValueError("No hay una demostración en marcha.")
        with localcontext(ACCOUNTING_CONTEXT):
            at = self.scanner.at
            opens = self.provider.openings()
            try:
                if tuple(opens) != ASSETS or any(a != op.asset for a, op in opens.items()):
                    raise ValueError("Lote incompleto.")
                for op in opens.values():
                    validate_opening(op, at)
            except (ValueError, AttributeError, TypeError):
                self._reject("data")
                self._technical("data")
                return self._commit("error")
            # En esta fase todavía no existen el máximo, mínimo ni cierre del siguiente minuto.
            for asset, p in list(self.portfolio.positions.items()):
                p.mark, p.liquidity = opens[asset].price, opens[asset].liquidity
                if trigger := p.at_open(p.mark):
                    self._exit(p, at, *trigger)
            for op in opens.values():
                self._attempt(op)
            try:
                batch = self.provider.next()
                if any(q.bar.open != opens[a].price or q.spread != opens[a].spread
                       or q.liquidity != opens[a].liquidity for a, q in batch.items()):
                    raise ValueError("La apertura no coincide con el cierre recibido.")
                contexts = self.scanner.update(batch, at+MINUTE)
            except (ValueError, TypeError, AttributeError, KeyError, ArithmeticError):
                return self._invalid_close()
            for asset in ASSETS:
                self._manage(batch[asset])
            self.portfolio.record(self.scanner.at)
            halt = self.risk.halt(self.portfolio)
            if halt:
                self.state, self.problem = "paused", halt
                self._cancel()
                self._event("PAUSE", "control", REASONS[halt], code=halt)
            elif not all([self._analyze(c) for c in contexts.values()]):
                self._technical("model")
            else:
                self.errors, self.problem = 0, None
            return self._commit("tick")

    def pause(self):
        if self.state != "running":
            raise ValueError("La demostración no está en marcha.")
        self.state = "paused"
        self._event("PAUSE", "control", "Reloj detenido. La cartera virtual permanece congelada.")
        with localcontext(ACCOUNTING_CONTEXT):
            return self._commit("pause")

    def resume(self):
        if self.state != "paused" or self.risk.halt(self.portfolio):
            raise ValueError("No se puede reanudar esta sesión. Revisá el riesgo y detenela.")
        self.state, self.problem, self.errors = "running", None, 0
        self._event("WATCH", "control", "Se reanudó el reloj de la simulación.")
        with localcontext(ACCOUNTING_CONTEXT):
            return self._commit("resume")

    def stop(self):
        if self.state == "stopped":
            return self.last
        if self.state == "error":
            raise ValueError("La sesión quedó interrumpida. Se conserva el último corte.")
        with localcontext(ACCOUNTING_CONTEXT):
            self.state = "stopped"
            self._cancel()
            for p in list(self.portfolio.positions.values()):
                self._exit(p, self.scanner.at, p.mark, "manual")
            self._event("PAUSE", "stop", "Sesión detenida. El diario está disponible para consulta.")
            return self._commit("stop")
