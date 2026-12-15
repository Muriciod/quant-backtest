"""Economía previa en la apertura y recorridos posteriores de trades cerrados."""
from dataclasses import dataclass
from decimal import Decimal, localcontext
from typing import TYPE_CHECKING

from .data import MarketData
from .execution import ACCOUNTING_CONTEXT, BPS, ZERO, ExecutionCosts, Fill, Side

if TYPE_CHECKING:
    from .portfolio import Trade


@dataclass(frozen=True, slots=True)
class Economics:
    entry_cost: Decimal
    stop_exit_cost: Decimal
    target_exit_cost: Decimal
    cost_r: Decimal
    break_even: Decimal
    break_even_bp: Decimal
    gross_rr: Decimal
    net_rr: Decimal
    risk: Decimal
    target_profit: Decimal


def evaluate_entry(buy: Fill, stop: Decimal, target: Decimal, unit_loss: Decimal,
                   costs: ExecutionCosts) -> Economics:
    """Cotización tentativa, sin acceso al rango de la vela ni al saldo futuro."""
    with localcontext(ACCOUNTING_CONTEXT):
        opening = buy.reference_price
        if buy.side != Side.BUY or not ZERO < stop < opening < target or min(unit_loss, buy.quantity) <= 0:
            raise ValueError("cotización long inválida")
        at_stop = costs.fill(Side.SELL, stop, ZERO, buy.quantity)
        at_target = costs.fill(Side.SELL, target, ZERO, buy.quantity)
        entry_cost = buy.fee + buy.slippage
        target_cost = at_target.fee + at_target.slippage
        risk = unit_loss * buy.quantity
        profit = at_target.notional-at_target.fee-(buy.notional+buy.fee)
        exit_factor = (1-costs.slippage_bps/BPS)*(1-costs.exit_fee_bps/BPS)
        break_even = buy.price*(1+costs.entry_fee_bps/BPS)/exit_factor
        return Economics(entry_cost, at_stop.fee+at_stop.slippage, target_cost,
                         (entry_cost+target_cost)/risk, break_even, (break_even/opening-1)*BPS,
                         (target-opening)/(opening-stop), profit/risk, risk, profit)


@dataclass(frozen=True, slots=True)
class Excursions:
    mfe_r: Decimal
    mae_r: Decimal
    mfe_minutes_upper: float
    mae_minutes_upper: float
    capture: Decimal | None
    censored: bool


def excursions(market: MarketData, trade: "Trade") -> Excursions:
    """Cotas observables desde la apertura. Jamás atribuir a la posición el resto de la vela de salida."""
    from .engine import RESEARCH_END

    entry, exit_ = trade.entry, trade.exit
    start, step = market.candles[0].timestamp, market.interval
    a, b = (entry.executed_at-start)//step, (exit_.executed_at-start)//step
    if (not entry.risk or not 0 <= a <= b < len(market.candles)
            or market.candles[b].timestamp+step > RESEARCH_END
            or market.candles[a].timestamp != entry.executed_at
            or market.candles[b].timestamp != exit_.executed_at):
        raise ValueError("trade protegido fuera de la serie admisible")
    opening = entry.fill.reference_price
    high = low = opening
    up = down = 0
    for i in range(a, b+1):
        bar = market.candles[i]
        # El open es conocido incluso si se sale antes de observar el rango.
        if bar.open > high:
            high, up = bar.open, i-a
        if bar.open < low:
            low, down = bar.open, i-a
        if i == b:
            if not exit_.intrabar:
                break
            h = l = exit_.fill.reference_price
        else:
            h, l = bar.high, bar.low
        if h > high:
            high, up = h, i-a+1
        if l < low:
            low, down = l, i-a+1
    with localcontext(ACCOUNTING_CONTEXT):
        q = entry.fill.quantity
        minutes = step.total_seconds()/60
        favorable = (high-opening)*q
        return Excursions(favorable/entry.risk, (opening-low)*q/entry.risk,
                          up*minutes, down*minutes, trade.gross_pnl/favorable if favorable else None,
                          exit_.intrabar)
