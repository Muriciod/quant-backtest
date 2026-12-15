"""Calentamiento cronológico sin trasladar órdenes ni posiciones entre ventanas."""

from decimal import Decimal, localcontext

from .data import MarketData
from .engine import RESEARCH_END
from .execution import ACCOUNTING_CONTEXT, ZERO
from .portfolio import AccountSnapshot
from .strategies import Strategy


def warm_indicators(strategy: Strategy, train: MarketData, test: MarketData, bars: int, cash: Decimal):
    if not train.candles or not test.candles or not 0 < bars <= len(train.candles):
        raise ValueError("historial de calentamiento insuficiente")
    if (train.symbol, train.interval) != (test.symbol, test.interval):
        raise ValueError("series de desarrollo y validación incompatibles")
    if any(c.timestamp + test.interval > RESEARCH_END for c in test.candles):
        raise ValueError("reserva temporal de 2025")
    if train.interval.total_seconds() <= 0 or any(
        c.timestamp != test.candles[0].timestamp + i * test.interval for i, c in enumerate(test.candles)
    ):
        raise ValueError("intervalo o continuidad de validación incorrectos")
    history = train.candles[-bars:]
    first = test.candles[0].timestamp - bars * train.interval
    if any(c.timestamp != first + i * train.interval for i, c in enumerate(history)):
        raise ValueError("el calentamiento debe preceder inmediatamente a la validación")
    with localcontext(ACCOUNTING_CONTEXT):
        for bar in history:
            account = AccountSnapshot(bar.timestamp + train.interval, cash, ZERO, cash, ZERO, ZERO)
            strategy.on_close(bar, account)
