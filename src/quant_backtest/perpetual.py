"""Una posición lineal en moneda cotizada, con cantidad firmada y sin apalancamiento."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal, localcontext

from .execution import ACCOUNTING_CONTEXT, BPS, ZERO, ExecutionCosts, decimal_number, positive_amount


@dataclass(frozen=True, slots=True)
class Settlement:
    exit: Decimal
    gross: Decimal
    funding: Decimal
    fees: Decimal
    slippage: Decimal
    net: Decimal


def funding_cash(quantity: Decimal, rate: Decimal, mark: Decimal) -> Decimal:
    with localcontext(ACCOUNTING_CONTEXT):
        return -decimal_number(quantity, "cantidad") * positive_amount(mark, "marca") * decimal_number(rate, "tasa")


class LinearPosition:
    def __init__(self, at: datetime, capital: Decimal, quantity: Decimal, reference: Decimal,
                 costs: ExecutionCosts):
        if at.utcoffset() != timedelta(0):
            raise ValueError("se requiere UTC")
        self.last = at
        self.closed = False
        self.capital = positive_amount(capital, "capital")
        self.quantity = decimal_number(quantity, "cantidad")
        if not self.quantity:
            raise ValueError("cantidad nula")
        self.reference = positive_amount(reference, "apertura")
        self.costs = costs
        self.funding = ZERO
        with localcontext(ACCOUNTING_CONTEXT):
            self.slip_rate = (1 if quantity > 0 else -1) * costs.slippage_bps / BPS
            self.entry = self.reference * (1 + self.slip_rate)
            nominal = abs(self.quantity) * self.entry
            self.entry_fee = nominal * costs.entry_fee_bps / BPS
            if nominal + self.entry_fee > self.capital:
                raise ValueError("capital insuficiente")
            self.check_exposure(self.reference)

    def _check_time(self, at):
        if self.closed or at.utcoffset() != timedelta(0) or at <= self.last:
            raise ValueError("posición cerrada o instante inválido")

    def equity(self, mark: Decimal) -> Decimal:
        with localcontext(ACCOUNTING_CONTEXT):
            unrealized = self.quantity * (positive_amount(mark, "marca") - self.entry)
            return self.capital - self.entry_fee + self.funding + unrealized

    def check_exposure(self, mark: Decimal) -> None:
        with localcontext(ACCOUNTING_CONTEXT):
            if self.equity(mark) < abs(self.quantity) * mark:
                raise ValueError("el nominal a marca excede el patrimonio")

    def fund(self, at: datetime, rate: Decimal, mark: Decimal) -> Decimal:
        self._check_time(at)
        with localcontext(ACCOUNTING_CONTEXT):
            cash = funding_cash(self.quantity, rate, mark)
            self.check_exposure(mark)
            if self.equity(mark) + cash < abs(self.quantity) * mark:
                raise ValueError("funding excede el capital disponible")
            self.funding += cash
            self.last = at
            return cash

    def settlement(self, reference: Decimal) -> Settlement:
        """Flujos del cierre. El propietario de la cuenta controla la garantía compartida o aislada."""
        with localcontext(ACCOUNTING_CONTEXT):
            price = positive_amount(reference, "salida") * (1 - self.slip_rate)
            fees = self.entry_fee + abs(self.quantity) * price * self.costs.exit_fee_bps / BPS
            gross = self.quantity * (reference - self.reference)
            slippage = abs(self.quantity) * (abs(price - reference) + abs(self.entry - self.reference))
            net = self.quantity * (price - self.entry) + self.funding - fees
            return Settlement(price, gross, self.funding, fees, slippage, net)

    def close(self, at: datetime, reference: Decimal) -> Settlement:
        self._check_time(at)
        with localcontext(ACCOUNTING_CONTEXT):
            self.check_exposure(reference)
            result = self.settlement(reference)
            if self.capital + result.net < 0:
                raise ValueError("saldo negativo al cerrar")
            self.closed = True
            return result
