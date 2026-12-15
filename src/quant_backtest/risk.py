from decimal import Decimal

from .execution import Fill, Side


def rejection_reason(fill: Fill, cash: Decimal, quantity: Decimal) -> str | None:
    if fill.side == Side.BUY:
        if quantity > 0:
            return "position_already_open"
        if fill.notional + fill.fee > cash:
            return "insufficient_cash"
    elif quantity == 0:
        return "no_position"
    return None
