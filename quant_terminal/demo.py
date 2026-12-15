"""Interfaz de solo dos ejemplos, sin opción para pasar una ruta al simulador."""
import re
from datetime import UTC, datetime
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

from quant_backtest.data import load_market
from quant_backtest.strategies import LIBRARY, create_strategy, strategy_spec

EXAMPLES = {
    "ETH": ("1h", "66e2af58b9cfb6fe264508013493f926ad0ea2ebbfae3bba53accf820467d6d6"),
    "BTC": ("1d", "64b836b3a1d74acf51a2f643a68c637e131fbf72a40f0754eebf4a28d1ad885a"),
}


def _file(root, asset):
    if asset not in EXAMPLES:
        raise ValueError("Elegí una de las dos demostraciones disponibles.")
    return root / "examples" / f"{asset.lower()}_usdt_sintetico.csv"


def _load(root, asset):
    path = _file(root, asset)
    interval, digest = EXAMPLES[asset]
    if path.stat().st_size > 16_384 or sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("La huella del ejemplo cambió. Restaurá la distribución original.")
    market = load_market(path, f"{asset}/USDT", interval)
    if market.sha256 != digest:
        raise ValueError("La huella del ejemplo cambió durante la lectura.")
    return market


def inventory(root: Path):
    rows = []
    for asset, (interval, _) in EXAMPLES.items():
        path = _file(root, asset)
        row = dict(id="demo-" + asset, label=f"Ejemplo de {asset}", assets=[asset],
                   intervals=[interval], source="Sintético · incluido", path=str(path),
                   start=None, end=None, bytes=None, verified=None, coverage=None,
                   available=False, quality="Sin verificar", missing="Ejemplo ausente o modificado")
        try:
            candles = _load(root, asset).candles
            row.update(start=str(candles[0].timestamp.date()), end=str(candles[-1].timestamp.date()),
                       bytes=path.stat().st_size, verified=datetime.now(UTC).isoformat(),
                       available=True, coverage=f"{len(candles)} velas continuas",
                       quality="Huella y continuidad verificadas", missing=None)
        except (OSError, ValueError):
            pass
        rows.append(row)
    return rows


def read(root, asset, interval, date, *, causal=False, timestamp_ms=None):
    data = _load(root, asset)
    if interval != EXAMPLES[asset][0] or type(causal) is not bool:
        raise ValueError("El intervalo debe coincidir con el ejemplo.")
    start, end = data.candles[0].timestamp, data.candles[-1].timestamp
    day = datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=UTC)
    if not start <= day <= end:
        raise ValueError("La fecha está fuera de la demostración.")
    t = timestamp_ms if timestamp_ms is not None else int(day.timestamp() * 1000)
    step = int(data.interval.total_seconds() * 1000)
    index, remainder = divmod(t - int(start.timestamp() * 1000), step)
    if type(t) is not int or remainder or not 0 <= index < len(data.candles):
        raise ValueError("Elegí la apertura de una vela del ejemplo.")
    visible = data.candles[:index + 1] if causal else data.candles
    bars = [dict(t=int(c.timestamp.timestamp() * 1000), o=float(c.open), h=float(c.high),
                 l=float(c.low), c=float(c.close), v=float(c.volume), gap=False)
            for c in visible]
    return dict(bars=bars, index=index, source="Ejemplo sintético", step_ms=step,
                start=str(start.date()), end=str(end.date()),
                previous_ms=t - step if index else None,
                next_ms=t + step if index + 1 < len(data.candles) else None,
                notes={"demo": "El ejemplo incluye solamente precios y volumen ficticios."})


def strategies():
    return {name: strategy_spec({"name": name})[1] for name in LIBRARY}


def _number(value, low=0, high=9999, label="El costo"):
    raw = str(value).strip().replace(",", ".")
    if re.fullmatch(r"-?[0-9]{1,10}(\.[0-9]{1,8})?", raw):
        number = Decimal(raw)
        if low <= number <= high:
            return number
    raise ValueError(f"{label} debe estar entre {low} y {high}, con hasta 8 decimales.")


def _strategy(name, params):
    defaults = strategies().get(name)
    if defaults is None or not isinstance(params, dict) or params.keys() - defaults.keys():
        raise ValueError("Estrategia o parámetros fuera de la lista de demostración.")
    parsed = {}
    for key, value in params.items():
        if key in {"threshold", "upper", "lower", "deviations"}:
            parsed[key] = _number(value, -1 if key == "threshold" else 0, 100, "El parámetro")
        elif re.fullmatch("[1-9][0-9]{0,2}", str(value)):
            parsed[key] = int(value)
        else:
            raise ValueError("Las ventanas requieren de 1 a 999 velas enteras.")
    return create_strategy(name, parsed)


def _reason(metric, trades):
    if metric in {"sharpe", "sortino", "calmar"}:
        return "La serie es insuficiente, el divisor es cero o el valor no es finito."
    if not trades:
        return "No se cerró ninguna operación."
    return "No hay operaciones ganadoras." if metric == "average_win" else "No hay operaciones perdedoras."


def simulate(root, *, dataset, strategy, capital, position, entry, exit, slippage, params):
    from quant_backtest.engine import run_backtest
    from quant_backtest.execution import ExecutionCosts
    from quant_backtest.metrics import calculate_metrics

    cash = _number(capital, Decimal("0.01"), 1_000_000_000, "El capital virtual")
    notional = _number(position, Decimal("0.01"), cash, "El tamaño de posición")
    costs = ExecutionCosts(*(_number(v) for v in (entry, exit, slippage)))
    if notional * (1 + costs.entry_fee_bps / 10000) > cash:
        raise ValueError("Reducí la posición para que el capital cubra también la comisión de entrada.")
    result = run_backtest(_load(root, dataset), _strategy(strategy, params),
                          initial_cash=cash, order_notional=notional, costs=costs)
    metrics, drawdown = calculate_metrics(result)
    curve = [dict(t=int(row.timestamp.timestamp() * 1000), equity=float(row.equity), drawdown=float(dd))
             for row, dd in zip(result.equity, drawdown, strict=True)]
    trades = [dict(start=int(t.entry.executed_at.timestamp() * 1000),
                   end=int(t.exit.executed_at.timestamp() * 1000),
                   entry=float(t.entry.fill.price), exit=float(t.exit.fill.price),
                   quantity=float(t.entry.fill.quantity), gross=float(t.gross_pnl), net=float(t.net_pnl))
              for t in result.trades]
    return dict(metrics=metrics, curve=curve, trades=trades, open=bool(result.equity[-1].quantity),
                rejected=sum(o.status == "rejected" for o in result.orders),
                reasons={k: _reason(k, trades) for k, v in metrics.items() if v is None})
