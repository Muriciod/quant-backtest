"""Inventario local de contado, sin operaciones ni simulaciones."""
from datetime import UTC, date, datetime
from hashlib import sha256
import json
from pathlib import Path


# Catálogo c63e3a4. Primero SHA-256 de nombres ordenados unidos por LF y luego
# SHA-256 de los digests binarios de manifest.json en ese orden. Fin exclusivo.
_NAMES = {
    "15m": "2d848427cc688c2fb6cd6cef0025608ea08fc7a05124c975f1afc4a28040e668",
    "1h": "b7339ad499ce7f8ff3f746a700d2f3802abc43833ed5c3513cae2bfdf8eb8c02",
    "4h": "04e03557220acaffff6bf165a47addfb5112c468bba363efb522dc88d983a3b9",
    "1d": "c65f721c3f16cc189f3cbe08bfdbbaf047403fcc38200f1f6bb95bc80a25556a",
}
_MANIFESTS = {
    "spot-btc-15m": "f2a066f34d1d8ebdc3c89b4f329153d72b4047519f9f4e5d70118e617a2e0dfc",
    "spot-btc-1h": "d2e483b7795310b44534eebc9b32ae294b63d399f46a83c4a3f0ce378819d8cf",
    "spot-btc-4h": "611983fed9ba09daefa510f2a683b9bfc6ead162390b546d5e890f2468ef93c7",
    "spot-btc-1d": "7c3cecab26e10f94aef2e632e412197a94442b10bb80d16d941c7cf941f4fa92",
    "spot-eth-15m": "f87dfc144f6ee913d9e8f8fcc478218b4f0e235eddbed825437ddbdb3c0ab678",
    "spot-eth-1h": "47f3537e4fb0abc9239bdc52b252d7e04ee47373fb1c11e6a999e5b694bdc27f",
    "spot-eth-4h": "a52dffd7985d52e403a4433cbc4a94ae66c01aea182817bd8b6044b0d82b74fe",
    "spot-eth-1d": "1f19ee09fca736f6d7bb915002ccd30afd6a47a9429ae7f7043b7592675af3f7",
}


def _local(path):
    path = path.absolute()
    if path.anchor.startswith("\\\\") or path.resolve(strict=True) != path:
        raise ValueError("La ruta del catálogo debe ser local y sin redirecciones.")
    return path


def _catalog(folder, dataset_id, interval):
    # Filtrar por nombre antes de entrar en una carpeta o abrir cualquier manifiesto.
    names = sorted(p.name for p in _local(folder).iterdir()
                   if len(p.name) == 21 and p.name[10] == "_"
                   and p.name[:10] < p.name[11:] <= "2025-01-01")
    if sha256("\n".join(names).encode()).hexdigest() != _NAMES[interval]:
        raise ValueError("Faltan tramos o cambió el catálogo de contado.")
    digest = sha256()
    records = {}
    for name in names:
        path = _local(folder / name / "manifest.json")
        with path.open("rb") as stream:
            raw = stream.read(32769)
        if len(raw) > 32768:
            raise ValueError("Manifiesto fuera de tamaño.")
        digest.update(sha256(raw).digest())
        records[name] = raw
    if digest.hexdigest() != _MANIFESTS[dataset_id]:
        raise ValueError("SHA-256 incorrecto en los manifiestos de contado.")
    return records


def _status(project, dataset_id, check):
    _, asset, interval = dataset_id.split("-")
    asset = asset.upper()
    path = f"market-data/processed/{asset}USDT/{interval}"
    info = dict(id=dataset_id, label=f"Contado · {asset}/USDT · {interval}",
                assets=[asset], intervals=[interval], source="Binance Vision · contado",
                start="2017-08-17" if interval == "1d" else "2017-08-18", end="2024-12-31",
                path=path, bytes=None, available=False, verified=None, coverage="Sin datos locales")
    try:
        folder = project / path
        records = _catalog(folder, dataset_id, interval)
        days = set()
        found = size = 0
        for name, manifest in records.items():
            try:
                csv = _local(folder / name / "ohlcv.csv")
            except FileNotFoundError:
                continue
            length = csv.stat().st_size
            if not csv.is_file() or not 0 < length <= 6_500_000:
                raise ValueError(f"CSV de contado inválido en {name}.")
            if check:
                with csv.open("rb") as stream:
                    raw = stream.read(length + 1)
                if len(raw) != length or sha256(raw).hexdigest() != json.loads(manifest)["sha256"]:
                    raise ValueError(f"SHA-256 distinto para el CSV de {name}.")
            # Los históricos del mismo contrato se solapan. Contar cada día una vez.
            a, b = (date.fromisoformat(d).toordinal() for d in name.split("_"))
            days.update(range(a, b))
            size += length
            found += 1
        total = len(records)
        if not found or (check and found != total):
            raise ValueError(f"Faltan CSV de contado ({found}/{total} disponibles).")
        first, last = min(days), max(days)
        holes = last - first + 1 - len(days)
        missing = []
        if found != total:
            missing.append(f"Faltan {total - found} CSV.")
        if holes:
            missing.append(f"{holes} {'día' if holes == 1 else 'días'} sin cobertura entre extremos.")
        info.update(available=True, bytes=size, start=date.fromordinal(first).isoformat(),
                    end=date.fromordinal(last).isoformat(), missing=" ".join(missing) or None,
                    coverage=f"{found}/{total} CSV · {len(days)} días UTC distintos",
                    quality="CSV sin verificar")
        if check:
            info.update(quality="SHA-256 de manifiestos y CSV verificado",
                        verified=datetime.now(UTC).isoformat(timespec="seconds"))
    except (OSError, RuntimeError, ValueError) as exc:
        reason = str(exc) if isinstance(exc, ValueError) else "Catálogo local ausente o inaccesible."
        if check:
            raise ValueError(reason) from exc
        info.update(quality="No disponible", missing=reason)
    return info


def inventory(project: Path) -> list[dict]:
    """Comprueba el catálogo y cuenta los CSV locales sin leerlos."""
    return [_status(project, name, False) for name in _MANIFESTS]


def verify(project: Path, dataset_id: str) -> dict:
    """Contrasta los CSV del grupo con los manifiestos fijados, sin abrir ZIP."""
    if type(dataset_id) is not str or dataset_id not in _MANIFESTS:
        raise ValueError("Grupo de contado desconocido.")
    return _status(project, dataset_id, True)
