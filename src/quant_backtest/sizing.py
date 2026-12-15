from dataclasses import dataclass
from decimal import Decimal, ROUND_DOWN, localcontext

from .execution import BPS, ExecutionCosts, Side, decimal_number, positive_amount


def affordable(budget: Decimal, costs: ExecutionCosts) -> Decimal:
    with localcontext() as context:
        context.rounding = ROUND_DOWN
        return budget * BPS / (BPS + costs.entry_fee_bps)


@dataclass(frozen=True, slots=True)
class Sizing:
    model: str = "fixed"
    fraction: Decimal | None = None

    def __post_init__(self):
        if self.model == "fixed" and self.fraction is None:
            return
        if self.model not in ("equity", "budget"):
            raise ValueError("sizing admite fixed sin fraction, o equity y budget con fraction")
        fraction = positive_amount(self.fraction, "fraction")
        if fraction > 1:
            raise ValueError("fraction debe ser como máximo 1")
        object.__setattr__(self, "fraction", fraction)

    def amount(self, nominal: Decimal, equity: Decimal, costs: ExecutionCosts) -> Decimal:
        if self.model == "fixed":
            return nominal
        budget = equity * self.fraction
        return affordable(budget, costs) if self.model == "budget" else budget


@dataclass(frozen=True, slots=True)
class Protection:
    """Entrada spot long. El stop es absoluto, el objetivo se fija al abrir."""
    stop: Decimal
    reward: Decimal
    bars: int
    fraction: Decimal = Decimal(".0025")
    limit: Decimal = Decimal(".0025")
    max_amount: Decimal | None = None
    max_cost_r: Decimal | None = None
    min_net_rr: Decimal | None = None

    def __post_init__(self):
        for key in ("stop", "reward", "fraction", "limit", "max_amount"):
            if key == "max_amount" and self.max_amount is None:
                continue
            object.__setattr__(self, key, positive_amount(getattr(self, key), key))
        if type(self.bars) is not int or self.bars < 1 or not self.fraction <= self.limit <= 1:
            raise ValueError("plazo o riesgo fuera de los límites")
        for key in ("max_cost_r", "min_net_rr"):
            if getattr(self, key) is not None:
                value = decimal_number(getattr(self, key), key)
                if value < 0:
                    raise ValueError("límite económico negativo")
                object.__setattr__(self, key, value)

    def size(self, opening: Decimal, cash: Decimal, costs: ExecutionCosts):
        if opening <= self.stop:
            raise ValueError("stop inválido en la apertura")
        buy = costs.fill(Side.BUY, opening, opening, Decimal(0))
        sell = costs.fill(Side.SELL, self.stop, Decimal(0), Decimal(1))
        loss = buy.price * (1 + costs.entry_fee_bps/BPS) - (sell.price - sell.fee)
        budget = min(cash * self.fraction, self.max_amount or cash)
        with localcontext() as ctx:
            ctx.rounding = ROUND_DOWN
            nominal = min(affordable(cash, costs), budget / loss * buy.price)
        return nominal, loss, opening + self.reward * (opening - self.stop)
