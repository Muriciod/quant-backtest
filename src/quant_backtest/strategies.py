from collections import deque
from decimal import Decimal
from inspect import signature
from enum import Enum, auto
from typing import Protocol

from .data import Candle
from .execution import decimal_number, positive_amount
from .portfolio import AccountSnapshot
from .sizing import Protection


class Signal(Enum):
    HOLD = auto()
    ENTER = auto()
    EXIT = auto()


class Strategy(Protocol):
    def on_close(self, candle: Candle, account: AccountSnapshot) -> Signal | Protection: ...


class BuyAndHold:
    def __init__(self) -> None:
        self._submitted = False

    def on_close(self, candle: Candle, account: AccountSnapshot) -> Signal:
        if self._submitted:
            return Signal.HOLD
        self._submitted = True
        return Signal.ENTER


def validate_ema_windows(fast: int, slow: int) -> None:
    if type(fast) is not int or type(slow) is not int or not 0 < fast < slow:
        raise ValueError("ventanas EMA inválidas; se requieren enteros con 0 < fast < slow")


class EMACrossover:
    def __init__(self, fast: int = 20, slow: int = 50) -> None:
        validate_ema_windows(fast, slow)
        self._fast_period = fast
        self._slow_period = slow
        self._fast: Decimal | None = None
        self._slow: Decimal | None = None
        self._bars = 0

    def on_close(self, candle: Candle, account: AccountSnapshot) -> Signal:
        close = candle.close
        self._bars += 1
        if self._fast is None or self._slow is None:
            self._fast = self._slow = close
            return Signal.HOLD
        previous = self._fast - self._slow
        self._fast += 2 * (close - self._fast) / (self._fast_period + 1)
        self._slow += 2 * (close - self._slow) / (self._slow_period + 1)
        if self._bars <= self._slow_period:
            return Signal.HOLD
        current = self._fast - self._slow
        return _decision(account, previous <= 0 < current, previous >= 0 > current)


def _decision(account: AccountSnapshot, enter: bool, exit_position: bool) -> Signal:
    if account.quantity == 0 and enter:
        return Signal.ENTER
    if account.quantity > 0 and exit_position:
        return Signal.EXIT
    return Signal.HOLD


def _window(size: int) -> int:
    if type(size) is not int or size < 1:
        raise ValueError("la ventana debe ser un entero positivo")
    return size


class Donchian:
    def __init__(self, entry=20, exit=10):
        self.highs = deque(maxlen=_window(entry))
        self.lows = deque(maxlen=_window(exit))

    def observe(self, candle):
        """Límites anteriores al cierre actual, sin tomar una decisión de cartera."""
        bounds = None
        if len(self.highs) == self.highs.maxlen and len(self.lows) == self.lows.maxlen:
            bounds = max(self.highs), min(self.lows)
        self.highs.append(candle.high)
        self.lows.append(candle.low)
        return bounds

    def on_close(self, candle, account):
        bounds = self.observe(candle)
        if bounds is None:
            return Signal.HOLD
        return _decision(account, candle.close > bounds[0], candle.close < bounds[1])


class Bollinger:
    def __init__(self, period=20, deviations=2):
        self.closes = deque(maxlen=_window(period))
        self.deviations = positive_amount(deviations, "deviations")

    def on_close(self, candle, account):
        self.closes.append(candle.close)
        if len(self.closes) < self.closes.maxlen:
            return Signal.HOLD
        mean = sum(self.closes) / len(self.closes)
        variance = sum((price - mean) ** 2 for price in self.closes) / len(self.closes)
        lower = mean - self.deviations * variance.sqrt()
        return _decision(account, candle.close < lower, candle.close >= mean)


class RSI:
    def __init__(self, period=14, lower=30, upper=50):
        self.period = _window(period)
        self.lower = decimal_number(lower, "lower")
        self.upper = decimal_number(upper, "upper")
        if not 0 <= self.lower < self.upper <= 100:
            raise ValueError("RSI requiere 0 ≤ lower < upper ≤ 100")
        self.previous = None
        self.gain = self.loss = Decimal(0)
        self.changes = 0

    def on_close(self, candle, account):
        prior, self.previous = self.previous, candle.close
        if prior is None:
            return Signal.HOLD
        delta = candle.close - prior
        gain, loss = max(delta, 0), max(-delta, 0)
        self.changes += 1
        if self.changes <= self.period:
            self.gain += gain
            self.loss += loss
            if self.changes < self.period:
                return Signal.HOLD
            self.gain /= self.period
            self.loss /= self.period
        else:
            self.gain = (self.gain * (self.period - 1) + gain) / self.period
            self.loss = (self.loss * (self.period - 1) + loss) / self.period
        total = self.gain + self.loss
        value = 100 * self.gain / total if total else 50
        return _decision(account, value <= self.lower, value >= self.upper)


class MACD:
    def __init__(self, fast=12, slow=26, signal=9):
        validate_ema_windows(fast, slow)
        self.fast, self.slow, self.signal = fast, slow, _window(signal)
        self.quick = self.long = self.line = self.histogram = None
        self.bars = 0

    def on_close(self, candle, account):
        self.bars += 1
        if self.quick is None:
            self.quick = self.long = candle.close
        self.quick += 2 * (candle.close - self.quick) / (self.fast + 1)
        self.long += 2 * (candle.close - self.long) / (self.slow + 1)
        if self.bars < self.slow:
            return Signal.HOLD
        spread = self.quick - self.long
        if self.line is None:
            self.line = spread
        self.line += 2 * (spread - self.line) / (self.signal + 1)
        previous, self.histogram = self.histogram, spread - self.line
        if self.bars < self.slow + self.signal:
            return Signal.HOLD
        return _decision(account, previous <= 0 < self.histogram, previous >= 0 > self.histogram)


class Momentum:
    def __init__(self, period=24, threshold=0):
        self.closes = deque(maxlen=_window(period))
        self.threshold = decimal_number(threshold, "threshold")

    def on_close(self, candle, account):
        signal = Signal.HOLD
        if len(self.closes) == self.closes.maxlen:
            change = candle.close / self.closes[0] - 1
            signal = _decision(account, change > self.threshold, change <= self.threshold)
        self.closes.append(candle.close)
        return signal


LIBRARY = {
    "buy_and_hold": BuyAndHold, "ema_crossover": EMACrossover, "donchian": Donchian,
    "bollinger": Bollinger, "rsi": RSI, "macd": MACD, "momentum": Momentum,
}


def create_strategy(name: str, parameters: dict) -> Strategy:
    if not isinstance(name, str) or name not in LIBRARY:
        raise ValueError(f"estrategia desconocida: {name}")
    try:
        return LIBRARY[name](**parameters)
    except (TypeError, OverflowError) as exc:
        raise ValueError(f"parámetros inválidos para {name}: {exc}") from exc


def strategy_spec(table: dict) -> tuple[str, dict]:
    if not isinstance(table, dict) or "name" not in table:
        raise ValueError("strategy requiere name")
    name = table["name"]
    params = {key: value for key, value in table.items() if key != "name"}
    create_strategy(name, params)
    defaults = {key: arg.default for key, arg in signature(LIBRARY[name]).parameters.items()}
    return name, defaults | params
