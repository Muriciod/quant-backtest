from collections.abc import Set
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
import tomllib

from .data import parse_interval
from .datasets import Snapshot, read_snapshot
from .execution import ExecutionCosts, positive_amount
from .sizing import Sizing
from .strategies import Strategy, create_strategy, strategy_spec


@dataclass(frozen=True, slots=True)
class Experiment:
    symbol: str
    interval: str
    csv: str
    csv_path: Path
    initial_cash: Decimal
    order_notional: Decimal
    costs: ExecutionCosts
    strategy: str
    fast: int | None = None
    slow: int | None = None
    dataset: Snapshot | None = None
    parameters: dict | None = None
    sizing: Sizing = Sizing()

    def create_strategy(self) -> Strategy:
        params = self.parameters
        if params is None and self.fast is not None and self.slow is not None:
            params = {"fast": self.fast, "slow": self.slow}
        return create_strategy(self.strategy, params or {})


def _check_keys(table: object, location: str, required: Set[str], optional: Set[str] = frozenset()) -> None:
    if not isinstance(table, dict):
        raise ValueError(f"{location} debe ser una tabla TOML")
    unknown = sorted(table.keys() - required - optional)
    missing = sorted(required - table.keys())
    if unknown:
        raise ValueError(f"{location}: claves desconocidas: {', '.join(unknown)}")
    if missing:
        raise ValueError(f"{location}: faltan claves: {', '.join(missing)}")


def parse_sizing(table: dict) -> Sizing:
    _check_keys(table, "sizing", {"model"}, {"fraction"})
    return Sizing(**table)


def load_config(path: str | Path) -> Experiment:
    path = Path(path)
    with path.open("rb") as file:
        config = tomllib.load(file, parse_float=Decimal)
    _check_keys(config, "configuración", {"data", "account", "strategy"}, {"costs", "sizing"})
    data = config["data"]
    account = config["account"]
    costs = config.get("costs", {})
    strategy = config["strategy"]
    _check_keys(data, "data", {"symbol", "interval"}, {"csv", "dataset"})
    _check_keys(account, "account", {"initial_cash", "order_notional"})
    _check_keys(costs, "costs", set(), {"entry_fee_bps", "exit_fee_bps", "slippage_bps"})
    name, parameters = strategy_spec(strategy)
    source_keys = data.keys() & {"csv", "dataset"}
    if len(source_keys) != 1:
        raise ValueError("data requiere exactamente una fuente: csv o dataset")
    source, = source_keys
    for key in ("symbol", source):
        if not isinstance(data[key], str) or not data[key].strip():
            raise ValueError(f"data.{key} debe ser texto no vacío")
    parse_interval(data["interval"])
    dataset = None
    csv = data[source]
    if source == "dataset":
        dataset = read_snapshot(path.parent / csv)
        if (dataset.key.symbol, dataset.key.interval) != (data["symbol"], data["interval"]):
            raise ValueError("symbol e interval deben coincidir con el manifiesto del dataset")
        csv = (Path(csv) / "ohlcv.csv").as_posix()
    return Experiment(
        symbol=data["symbol"], interval=data["interval"], csv=csv,
        csv_path=path.parent / csv,
        initial_cash=positive_amount(account["initial_cash"], "initial_cash"),
        order_notional=positive_amount(account["order_notional"], "order_notional"),
        costs=ExecutionCosts(**costs), strategy=name, fast=parameters.get("fast"), slow=parameters.get("slow"),
        dataset=dataset, parameters=parameters,
        sizing=parse_sizing(config.get("sizing", {"model": "fixed"})),
    )
