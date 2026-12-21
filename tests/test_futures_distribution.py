"""El producto lleva la receta y los agregados, nunca los originales ni los diarios."""
from pathlib import Path
import tomllib

import pytest

from quant_backtest import __version__
from quant_terminal import build
from quant_terminal.discovery.futures import contract, publication


def test_futures_files_verified_against_published_digests(tmp_path):
    assert contract.VERSION == "0.28.0"  # El estudio archivado conserva su propia versión.
    assert __version__ == build.VERSION == "0.32.0"
    assert tomllib.loads((build.ROOT/"pyproject.toml").read_text(encoding="utf8"))["project"]["version"] == __version__
    for file in (Path(contract.__file__).with_name("recipe.json"),publication.FILE):
        with pytest.raises(ValueError):
            build.check_futures(tmp_path)
        dest = tmp_path/"_internal"/file.relative_to(build.ROOT)
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(file.read_bytes())
    build.check_futures(tmp_path)
    dest.write_bytes(b"{}")
    with pytest.raises(ValueError):
        build.check_futures(tmp_path)


@pytest.mark.parametrize("name", ["manifest.json", "preflight.json", "primary.json", "receipt.json",
                                   "BTCUSDT-fundingRate-2022-01.zip.rest.json"])
def test_never_package_private_inputs_or_unneeded_source_files(tmp_path,name):
    (tmp_path/name).write_bytes(b"test")
    with pytest.raises(ValueError,match="inesperado"):
        build.check_bundle(tmp_path)
