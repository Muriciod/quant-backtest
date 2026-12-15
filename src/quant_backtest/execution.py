from dataclasses import dataclass
from decimal import Context, Decimal, ROUND_HALF_EVEN
from enum import StrEnum


ACCOUNTING_CONTEXT = Context(prec=34, rounding=ROUND_HALF_EVEN)
ZERO = Decimal(0)
BPS = Decimal(10_000)


def decimal_number(value: int | Decimal, name: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (int, Decimal)):
        raise ValueError(f"{name} debe ser un número decimal")
    number = Decimal(value)
    if not number.is_finite():
        raise ValueError(f"{name} debe ser finito")
    return number


def positive_amount(value: int | Decimal, name: str) -> Decimal:
    number = decimal_number(value, name)
    if number <= 0:
        raise ValueError(f"{name} debe ser positivo")
    return number


class Side(StrEnum):
    BUY = "buy"
    SELL = "sell"


@dataclass(frozen=True, slots=True)
class Fill:
    side: Side
    reference_price: Decimal
    price: Decimal
    quantity: Decimal
    notional: Decimal
    fee: Decimal
    slippage: Decimal


@dataclass(frozen=True, slots=True)
class ExecutionCosts:
    entry_fee_bps: Decimal = ZERO
    exit_fee_bps: Decimal = ZERO
    slippage_bps: Decimal = ZERO

    def __post_init__(self) -> None:
        for name in ("entry_fee_bps", "exit_fee_bps", "slippage_bps"):
            value = decimal_number(getattr(self, name), name)
            if not ZERO <= value < BPS:
                raise ValueError(f"{name} debe estar entre 0 y 10000 bps (excluido)")
            object.__setattr__(self, name, value)

    def fill(self, side: Side, open_price: Decimal, notional: Decimal, quantity: Decimal) -> Fill:
        if side == Side.BUY:
            price = open_price * (BPS + self.slippage_bps) / BPS
            quantity = notional / price
            fee_rate = self.entry_fee_bps
        else:
            price = open_price * (BPS - self.slippage_bps) / BPS
            notional = quantity * price
            fee_rate = self.exit_fee_bps
        slippage = quantity * abs(price - open_price)
        return Fill(side, open_price, price, quantity, notional, notional * fee_rate / BPS, slippage)
