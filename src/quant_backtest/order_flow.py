"""Flujo agresor agregado de velas completas de quince minutos."""
from collections import deque
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal, localcontext

from .engine import RESEARCH_END
from .execution import ACCOUNTING_CONTEXT

STEP = timedelta(minutes=15)


@dataclass(frozen=True, slots=True)
class Flow:
    buy: Decimal
    sell: Decimal
    delta: Decimal
    cvd: Decimal
    imbalance: Decimal | None
    relative_volume: Decimal | None
    displacement: Decimal


def measure(bars, lookback=96):
    if lookback < 1:
        raise ValueError("ventana de volumen inválida")
    history = deque()
    total = cumulative = Decimal(0)
    expected = None
    for bar in bars:
        if (bar.timestamp.utcoffset() != timedelta(0) or bar.timestamp + STEP > RESEARCH_END
                or bar.timestamp.timestamp() % 900 or expected is not None and bar.timestamp != expected):
            raise ValueError("se requiere un tramo continuo UTC de 15m anterior a 2025")
        expected = bar.timestamp + STEP
        buy = bar.taker_buy_base_asset_volume
        if buy is None or not 0 <= buy <= bar.volume:
            raise ValueError("se requiere volumen taker de compra válido")
        with localcontext(ACCOUNTING_CONTEXT):
            sell = bar.volume - buy
            delta = buy - sell
            cumulative += delta
            relative = bar.volume*lookback/total if total and len(history)==lookback else None
            flow = Flow(buy, sell, delta, cumulative, delta/bar.volume if bar.volume else None,
                        relative, bar.close/bar.open - 1)
            if len(history) == lookback:
                total -= history.popleft()
            history.append(bar.volume)
            total += bar.volume
        yield flow
