"""Decisiones al cierre para gestionar entradas protegidas."""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from .data import Candle
from .execution import BPS, ExecutionCosts
from .portfolio import Order


@dataclass(frozen=True, slots=True)
class ExitUpdate:
    close: bool = False
    stop: Decimal | None = None


@dataclass(frozen=True, slots=True)
class StopUpdate:
    entry_id: int
    effective_at: datetime
    stop: Decimal


def protect_profit(bar: Candle, entry: Order, costs: ExecutionCosts) -> ExitUpdate | None:
    buy = entry.fill
    factor = (1-costs.slippage_bps/BPS)*(1-costs.exit_fee_bps/BPS)
    basis = buy.notional+buy.fee
    mark = (bar.close*factor*buy.quantity-basis)/entry.risk
    if mark < 1:
        return None
    locked = mark-Decimal(".75")
    return ExitUpdate(stop=(basis+locked*entry.risk)/buy.quantity/factor)
