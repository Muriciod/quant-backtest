import argparse
from decimal import DecimalException
from pathlib import Path
import sys

from . import __version__
from . import dataset_cli
from .config import load_config
from .data import load_market
from .datasets import load_dataset
from .engine import RESEARCH_END, run_backtest
from .lab import run_lab
from .reporting import write_reports


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["data"]:
        return dataset_cli.main(argv[1:])
    if argv[:1] == ["lab"]:
        parser = argparse.ArgumentParser(prog="quant-backtest lab", description="Ejecuta un plan de investigación local.")
        parser.add_argument("plan", type=Path)
        parser.add_argument("--output", type=Path, required=True)
        parser.add_argument("--catalog", type=Path, help="ruta local alternativa para reproducir un plan archivado")
        args = parser.parse_args(argv[1:])
        try:
            count = run_lab(args.plan, args.output, args.catalog)
        except (OSError, ValueError, DecimalException) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        print(f"{count} experimentos registrados en {args.output}")
        return 0
    if argv[:1] == ["backtest"]:
        argv = argv[1:]
    parser = argparse.ArgumentParser(description="Simula una estrategia sobre velas OHLCV.",
                                     epilog="Subcomandos disponibles: data, backtest y lab. Consultá lab --help.")
    parser.add_argument("config", type=Path, help="archivo TOML del experimento")
    parser.add_argument("--output", type=Path, default=Path("results/backtest"), help="directorio nuevo para los reportes")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)

    try:
        config = load_config(args.config)
        if config.dataset is not None and config.dataset.key.end > RESEARCH_END.date():
            raise ValueError("el dataset alcanza la reserva temporal de 2025")
        market = (load_dataset(config.dataset) if config.dataset is not None
                  else load_market(config.csv_path, config.symbol, config.interval))
        result = run_backtest(market, config.create_strategy(), initial_cash=config.initial_cash,
                              order_notional=config.order_notional, costs=config.costs, sizing=config.sizing)
        metrics = write_reports(args.output, config, market, result)
    except (OSError, ValueError, DecimalException) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    print(f"{config.symbol} | {config.interval} | {config.strategy} | {len(market.candles)} velas")
    print(f"Capital inicial {metrics['capital_initial']:,.2f} | Capital final {metrics['capital_final']:,.2f}")
    print(f"PnL neto {metrics['net_pnl']:,.2f} | Rentabilidad neta {metrics['net_return']:.2%}")
    print(f"Rendimiento del subyacente {metrics['underlying_return']:.2%}")
    print(f"Drawdown maximo {metrics['max_drawdown']:.2%} | Exposicion {metrics['market_exposure']:.2%}")
    print(f"Operaciones cerradas {metrics['total_trades']} | Ordenes {len(result.orders)} | Costos {metrics['total_costs']:,.2f}")
    print(f"Entradas {metrics['entry_signals']} | Intenciones {metrics['entry_intents']} | "
          f"Presentadas {metrics['submitted']} | Rechazadas {metrics['rejections']} | Vencidas {metrics['expired']}")
    print(f"Reportes en {args.output}")
    return 0
