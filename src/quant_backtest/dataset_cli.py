import argparse
from pathlib import Path
import sys

from .binance_vision import INTERVALS, SYMBOLS
from .datasets import Catalog, DatasetKey, DEFAULT_ROOT, Snapshot, parse_date


def _date_arg(value: str):
    try:
        return parse_date(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def _show(snapshot: Snapshot) -> None:
    key = snapshot.key
    print(f"{key.symbol} | {key.interval} | [{key.start}, {key.end}) UTC | {snapshot.bars} velas")
    print(f"  {snapshot.path} | SHA-256 {snapshot.sha256}")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="quant-backtest data", description="Gestiona históricos públicos de Binance Spot.")
    commands = parser.add_subparsers(dest="command", required=True)
    fetch = commands.add_parser("fetch", help="descarga y valida un rango UTC")
    fetch.add_argument("symbol", choices=SYMBOLS)
    fetch.add_argument("interval", choices=INTERVALS)
    fetch.add_argument("--start", required=True, type=_date_arg)
    fetch.add_argument("--end", required=True, type=_date_arg, help="fecha UTC exclusiva")
    update = commands.add_parser("update", help="extiende un dataset conservando el original")
    update.add_argument("dataset", type=Path, help="directorio del dataset existente")
    update.add_argument("--end", required=True, type=_date_arg, help="nueva fecha UTC exclusiva")
    list_ = commands.add_parser("list", help="consulta los datasets procesados")
    verify = commands.add_parser("verify", help="verifica sin red el CSV, el manifiesto y los ZIP originales")
    verify.add_argument("datasets", nargs="*", type=Path, help="si se omite, verifica todo el catálogo")
    for command in (fetch, update, list_, verify):
        command.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="directorio del catálogo local")
    args = parser.parse_args(argv)
    catalog = Catalog(args.root)
    try:
        if args.command == "fetch":
            _show(catalog.download(DatasetKey(args.symbol, args.interval, args.start, args.end)))
        elif args.command == "update":
            _show(catalog.update(args.dataset, args.end))
        elif args.command == "list":
            snapshots = catalog.available()
            if not snapshots:
                print("Catálogo vacío.")
            for snapshot in snapshots:
                _show(snapshot)
        else:
            paths = args.datasets or [snapshot.path for snapshot in catalog.available()]
            if not paths:
                print("Catálogo vacío.")
            errors = False
            for path in paths:
                try:
                    _show(catalog.verify(path))
                except (OSError, ValueError) as exc:
                    errors = True
                    print(f"Error: {path}: {exc}", file=sys.stderr)
            return 2 if errors else 0
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    return 0
