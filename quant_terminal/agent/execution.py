"""Ejecución de mercado sintética y riesgo independiente del motor de decisiones."""
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from decimal import Decimal as D, localcontext

from quant_backtest.economics import evaluate_entry
from quant_backtest.execution import ACCOUNTING_CONTEXT, BPS, ZERO, ExecutionCosts, Side, positive_amount
from quant_backtest.perpetual import LinearPosition

from .market import FUNDING, MINUTE, SCENARIOS, START, ms, number, validate_opening
from .models import MODELS


@dataclass(frozen=True, slots=True)
class Settings:
    model: str = "rules"
    scenario: str = "mixed"
    seed: int = 26
    speed: int = 1
    capital: D = D(10000)
    size: D = D(10)
    risk: D = D(".5")
    exposure: D = D(60)
    positions: int = 3
    daily: D = D(3)
    drawdown: D = D(8)
    concentration: D = D(20)
    correlated: D = D(25)
    duration: int = 18
    errors: int = 1
    stop: D = D(60)
    target: D = D(110)
    fee: D = D(4)
    slippage: D = D(1)
    spread: D = D(2)
    latency: int = 0

    def __post_init__(self):
        if (type(self.model) is not str or self.model not in MODELS or self.scenario not in SCENARIOS
                or type(self.speed) is not int or self.speed not in (1, 4, 12, 30)):
            raise ValueError("Política, escenario o velocidad no disponible.")
        for k, (low, high) in BOUNDS.items():
            v = getattr(self, k)
            if type(v) in (int, float, D) and k not in INTEGERS:
                v = D(str(v))
                object.__setattr__(self, k, v)
            if ((k in INTEGERS and type(v) is not int)
                    or (k not in INTEGERS and (type(v) is not D or not v.is_finite()
                                                or v.as_tuple().exponent < -6))
                    or not low <= v <= high):
                raise ValueError(f"Valor fuera del intervalo {low} a {high}. Revisá los límites.")

    @classmethod
    def parse(cls, params):
        if type(params) is not dict or not params.keys() <= cls.__dataclass_fields__.keys():
            raise ValueError("Configuración de demostración inválida.")
        return cls(**params)

    def export(self):
        return {k: number(v) for k, v in asdict(self).items()}


INTEGERS = {"seed", "positions", "duration", "errors", "latency"}
BOUNDS = dict(capital=(1, 1000000), seed=(0, 2**31-1), size=(D(".01"), 50), positions=(1, 5),
              duration=(1, 1440), errors=(1, 10), stop=(1, 1000), target=(1, 2000), fee=(0, 100),
              slippage=(0, 100), spread=(0, 100), latency=(0, 5),
              **{k: (D(".001"), 100) for k in
                 ("risk", "exposure", "daily", "drawdown", "concentration", "correlated")})


class PaperExecutionEngine:
    def __init__(self, settings):
        self.cfg = settings
        self.costs = ExecutionCosts(settings.fee, settings.fee, settings.slippage+settings.spread/2)

    def estimate(self, op, side, amount):
        validate_opening(op, op.time)
        if type(side) is not int or side not in (1, -1) or op.spread != self.cfg.spread:
            raise ValueError("Dirección o spread de ejecución inválido.")
        with localcontext(ACCOUNTING_CONTEXT):
            amount = positive_amount(amount, "nominal")
            cfg, costs = self.cfg, self.costs
            stop = op.price*(1-side*cfg.stop/BPS)
            target = op.price*(1+side*cfg.target/BPS)
            qty = side*amount/op.price
            # LinearPosition cotiza ambos extremos sobre copias, antes de reservar capital.
            def preview(level):
                leg = LinearPosition(op.time, cfg.capital, qty, op.price, costs)
                return leg, leg.close(op.time+MINUTE, level)

            leg, win = preview(target)
            _, loss = preview(stop)
            fee = cfg.fee/BPS
            factor = (1-leg.slip_rate)*(1-side*fee)
            if side == 1:
                buy = costs.fill(Side.BUY, op.price, leg.entry*qty, ZERO)
                economics = evaluate_entry(buy, stop, target, -loss.net/qty, costs)
                breakeven, risk, profit = economics.break_even, economics.risk, economics.target_profit
            else:
                breakeven = leg.entry*(1-fee)/factor
                risk, profit = -loss.net, win.net
            elapsed = (op.time-START)//MINUTE
            payments = (elapsed+cfg.duration)//480-elapsed//480
            funding = -qty*op.price*FUNDING*payments
            # Para el filtro no se cuentan créditos futuros como reducción del riesgo.
            reserve = max(ZERO, -funding)
            risk += reserve
            profit -= reserve
            breakeven += reserve/(qty*factor)
            turnover = abs(qty)*(op.price+target)
            return dict(side=side, reference=op.price, amount=amount, quantity=qty,
                        entry=leg.entry, stop=stop, target=target, exit=win.exit, stop_exit=loss.exit,
                        entry_fee=leg.entry_fee, exit_fee=win.fees-leg.entry_fee, funding=funding,
                        spread=turnover*cfg.spread/(2*BPS), slippage=turnover*cfg.slippage/BPS,
                        risk=risk, potential=profit, expected=None, net_rr=profit/risk,
                        break_even=breakeven)

    def enter(self, op, estimate, identifier, reason, signal):
        validate_opening(op, op.time)
        leg = LinearPosition(op.time, self.cfg.capital, estimate["quantity"], op.price, self.costs)
        return PositionManager(identifier, op.asset, op.time, leg, estimate, reason,
                               signal, self.cfg, op.price, op.liquidity)


@dataclass(slots=True)
class PositionManager:
    id: str
    asset: str
    opened: datetime
    leg: LinearPosition
    estimate: dict
    reason: str
    signal: int
    cfg: Settings
    mark: D
    liquidity: D
    pending_exit: str | None = None

    @property
    def exposure(self):
        return abs(self.leg.quantity)*self.mark

    @property
    def net(self):
        return self.leg.equity(self.mark)-self.leg.capital

    def fund(self, at):
        if at > self.opened and (at-START)//MINUTE % 480 == 0:
            return self.leg.fund(at, FUNDING, self.mark)
        return ZERO

    def at_open(self, price):
        e = self.estimate
        side, stop, target = e["side"], e["stop"], e["target"]
        if self.pending_exit:
            return price, self.pending_exit
        if side*(price-stop) <= 0:
            return price, "gap"
        if side*(price-target) >= 0:
            return target, "target_gap"
        return None

    def trigger(self, bar):
        if gap := self.at_open(bar.open):
            return gap
        e = self.estimate
        side, stop, target = e["side"], e["stop"], e["target"]
        hit_stop = bar.low <= stop if side == 1 else bar.high >= stop
        hit_target = bar.high >= target if side == 1 else bar.low <= target
        if hit_stop:
            return stop, "ambiguous" if hit_target else "stop"
        if hit_target:
            return target, "target"
        return None

    def row(self, at):
        e = self.estimate
        base = abs(self.leg.quantity)*self.leg.reference
        spread = base*self.cfg.spread/(2*BPS)
        slippage = base*self.cfg.slippage/BPS
        fees = self.leg.entry_fee
        return dict(id=self.id, asset=self.asset, side=e["side"], opened=ms(self.opened),
                    entry=e["entry"], mark=self.mark, quantity=self.leg.quantity, stop=e["stop"],
                    target=e["target"], gross=self.leg.quantity*(self.mark-self.leg.reference),
                    fees=fees, spread=spread, slippage=slippage, funding=self.leg.funding,
                    costs=fees+slippage+spread-self.leg.funding, net=self.net, risk=e["risk"],
                    remaining=max(ZERO, e["risk"]+self.net), duration=(at-self.opened)//MINUTE,
                    entry_reason=self.reason, exit_reason=self.pending_exit, signal=self.signal)

    def settle(self, at, reference, reason):
        if abs(self.leg.quantity)*reference > self.liquidity:
            self.pending_exit = reason
            raise ValueError("Liquidez insuficiente para cerrar la posición.")
        # Desempate interno después de funding al mismo corte, sin cambiar la hora registrada.
        execution = at + timedelta(microseconds=1) if at == self.leg.last else at
        result = self.leg.close(execution, reference)
        turnover = abs(self.leg.quantity)*(self.leg.reference+reference)
        spread = turnover*self.cfg.spread/(2*BPS)
        return self.row(at) | dict(closed=ms(at), exit=result.exit, mark=reference, exit_reason=reason,
                                   net=result.net, gross=result.gross, fees=result.fees, spread=spread,
                                   slippage=result.slippage-spread, remaining=ZERO,
                                   costs=result.fees+result.slippage-result.funding)


class VirtualPortfolio:
    def __init__(self, settings):
        self.cfg = settings
        self.positions = {}
        self.closed = 0
        self.realized = self.fees = self.slippage = self.spread = self.funding = ZERO
        self.peak = self.daily_start = settings.capital
        self.day = START.date()
        self.max_drawdown = ZERO

    def exit(self, asset, at, reference, reason):
        result = self.positions[asset].settle(at, reference, reason)
        del self.positions[asset]
        self.realized += result["net"]
        self.fees += result["fees"]
        self.slippage += result["slippage"]
        self.spread += result["spread"]
        self.funding += result["funding"]
        self.closed += 1
        return result

    def snapshot(self):
        positions = self.positions.values()
        unrealized = sum((p.net for p in positions), ZERO)
        exposure = sum((p.exposure for p in positions), ZERO)
        initial = self.cfg.capital
        net = self.realized+unrealized
        equity = initial+net
        fees = self.fees+sum((p.leg.entry_fee for p in positions), ZERO)
        base = sum((abs(p.leg.quantity)*p.leg.reference for p in positions), ZERO)
        slippage = self.slippage+base*self.cfg.slippage/BPS
        spread = self.spread+base*self.cfg.spread/(2*BPS)
        funding = self.funding+sum((p.leg.funding for p in positions), ZERO)
        costs = fees+slippage+spread-funding
        return dict(initial=initial, equity=equity, exposure=exposure, available=equity-exposure,
                    realized=self.realized, unrealized=unrealized, gross=net+costs, net=net,
                    closed=self.closed, fees=fees, spread=spread, slippage=slippage, funding=funding,
                    costs=costs, drawdown=max(ZERO, 1-equity/self.peak), max_drawdown=self.max_drawdown,
                    peak=self.peak, daily_loss=max(ZERO, 1-equity/self.daily_start))

    def record(self, at):
        snap = self.snapshot()
        self.peak = max(self.peak, snap["equity"])
        self.max_drawdown = max(self.max_drawdown, snap["drawdown"])
        if at.date() != self.day:
            self.day = at.date()
            self.daily_start = snap["equity"]
        return self.snapshot()


REASONS = {
    "risk": "El riesgo al stop supera el límite por posición.",
    "exposure": "La exposición total superaría el límite o el capital disponible.",
    "concentration": "El importe supera el límite para este activo.",
    "correlated": "Se superaría la exposición conjunta en el mismo sentido.",
    "daily": "Se agotaría el presupuesto de pérdida diaria.",
    "drawdown": "Se superaría la caída máxima permitida desde el máximo de la cuenta.",
    "positions": "Se alcanzó el máximo de posiciones simultáneas.",
    "duplicate": "Ya hay una posición en este activo. No se amplía su tamaño.",
    "liquidity": "La liquidez simulada no alcanza para ejecutar el importe completo.",
    "costs": "Los costos dejan un beneficio potencial menor que el riesgo al stop.",
    "model": "La propuesta del modelo es inválida o está incompleta.",
    "data": "Faltan datos válidos y sincronizados. No se admite una entrada.",
    "stop": "El precio alcanzó el stop de protección.",
    "gap": "La apertura pasó el stop. Se usó el precio de apertura.",
    "target": "El precio alcanzó el objetivo.",
    "target_gap": "La apertura superó el objetivo. Se limitó la referencia al objetivo.",
    "ambiguous": "La vela tocó ambos límites. Se aplicó el stop por prudencia.",
    "time": "Se cumplió el tiempo máximo de la posición.",
    "manual": "Se detuvo la sesión. Cierre al último precio válido con costos.",
    "cancel": "La parada canceló la entrada pendiente.",
    "invalidated": "La posición no se pudo cerrar por liquidez insuficiente.",
}


class RiskManager:
    def __init__(self, settings):
        self.cfg = settings

    def halt(self, account):
        s = account.snapshot()
        if s["drawdown"]*100 >= self.cfg.drawdown:
            return "drawdown"
        if s["daily_loss"]*100 >= self.cfg.daily:
            return "daily"
        if s["available"] < 0:
            return "exposure"
        return None

    def reject(self, account, op, est):
        s, cfg = account.snapshot(), self.cfg
        positions = account.positions
        amount = max(est["amount"], abs(est["quantity"])*est["entry"])
        risk, equity = est["risk"], s["equity"]
        if est["net_rr"] < 1:
            return "costs"
        if amount > op.liquidity:
            return "liquidity"
        if op.asset in positions:
            return "duplicate"
        if len(positions) >= cfg.positions:
            return "positions"
        if risk > equity*cfg.risk/100:
            return "risk"
        # Al marcar al precio de referencia, tanto largos como cortos ya pagaron la entrada.
        marked = abs(est["quantity"])*op.price
        after = equity-est["entry_fee"]-est["quantity"]*(est["entry"]-op.price)

        def exceeds(limit, existing=ZERO):
            return (existing+amount > equity*limit/100
                    or existing+marked > after*limit/100)

        if exceeds(cfg.concentration):
            return "concentration"
        if exceeds(cfg.exposure, s["exposure"]):
            return "exposure"
        same = sum(p.exposure for p in positions.values() if p.estimate["side"] == est["side"])
        if exceeds(cfg.correlated, same):
            return "correlated"
        reserved = sum(max(ZERO, p.estimate["risk"]+p.net) for p in positions.values())
        floor = equity-risk-reserved
        if floor < account.daily_start*(1-cfg.daily/100):
            return "daily"
        if floor < account.peak*(1-cfg.drawdown/100):
            return "drawdown"
        return None
