from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, localcontext

from .economics import Economics
from .execution import ACCOUNTING_CONTEXT, Fill, Side, ZERO
from .sizing import Protection


@dataclass(frozen=True, slots=True)
class Order:
    id: int
    side: Side
    signal_bar: datetime
    signal_at: datetime
    status: str
    attempted_at: datetime | None = None
    reason: str | None = None
    fill: Fill | None = None
    intent_id: int | None = None
    requested_notional: Decimal | None = None
    protection: Protection | None = None
    risk: Decimal | None = None
    target: Decimal | None = None
    ambiguous: bool = False
    intrabar: bool = False
    economics: Economics | None = None

    @property
    def executed_at(self) -> datetime | None:
        return self.attempted_at if self.fill is not None else None


@dataclass(frozen=True, slots=True)
class Trade:
    entry: Order
    exit: Order
    gross_pnl: Decimal
    net_pnl: Decimal

    @property
    def r_multiple(self) -> Decimal | None:
        with localcontext(ACCOUNTING_CONTEXT):
            return self.net_pnl / self.entry.risk if self.entry.risk else None


@dataclass(frozen=True, slots=True)
class AccountSnapshot:
    timestamp: datetime
    cash: Decimal
    quantity: Decimal
    equity: Decimal
    realized_pnl: Decimal
    unrealized_pnl: Decimal


class Portfolio:
    def __init__(self, cash: Decimal) -> None:
        self.cash = cash
        self.quantity = ZERO
        self.realized_pnl = ZERO
        self.entry: Order | None = None
        self.trades: list[Trade] = []

    def apply_fill(self, order: Order) -> None:
        fill = order.fill
        assert fill is not None
        if fill.side == Side.BUY:
            self.cash -= fill.notional + fill.fee
            self.quantity = fill.quantity
            self.entry = order
        else:
            entry = self.entry
            assert entry is not None and entry.fill is not None
            gross = self.quantity * (fill.reference_price - entry.fill.reference_price)
            proceeds = fill.notional - fill.fee
            net = proceeds - (entry.fill.notional + entry.fill.fee)
            self.cash += proceeds
            self.realized_pnl += net
            self.trades.append(Trade(entry, order, gross, net))
            self.entry = None
            self.quantity = ZERO

    def snapshot(self, timestamp: datetime, price: Decimal) -> AccountSnapshot:
        market_value = self.quantity * price
        unrealized = ZERO
        if self.entry is not None:
            fill = self.entry.fill
            assert fill is not None
            unrealized = market_value - (fill.notional + fill.fee)
        return AccountSnapshot(timestamp, self.cash, self.quantity, self.cash + market_value, self.realized_pnl, unrealized)
