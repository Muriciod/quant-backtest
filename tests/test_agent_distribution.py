"""Barreras de distribución para la demostración local."""
import ast
import tomllib

import pytest

from quant_terminal.build import ROOT, VERSION, check_bundle, version_info


def test_release_version_consistent_with_project_metadata():
    assert VERSION == tomllib.loads((ROOT/"pyproject.toml").read_text(encoding="utf8"))["project"]["version"]
    assert f"StringStruct('ProductVersion', '{VERSION}')" in version_info()


@pytest.mark.parametrize("name", [
    "agent.sqlite3", "agent.sqlite3-shm", "agent.sqlite3-wal", "agente.sqlite",
    "diario.part", "demo-abc.json", "preferences.json",
])
def test_packaging_excludes_virtual_ledgers_and_exports(tmp_path, name):
    (tmp_path/name).write_bytes(b"QA")
    with pytest.raises(ValueError, match="inesperado"):
        check_bundle(tmp_path)


def test_the_agent_has_no_network_process_or_exchange_adapters():
    imports = set()
    for path in (ROOT/"quant_terminal"/"agent").glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf8"))):
            if isinstance(node, ast.Import):
                imports.update(a.name.split(".")[0] for a in node.names)
            if isinstance(node, ast.ImportFrom) and not node.level:
                imports.add(node.module.split(".")[0])
    assert imports <= {"collections", "contextlib", "copy", "csv", "dataclasses", "datetime",
                       "decimal", "functools", "hashlib", "json", "math", "numpy", "pathlib",
                       "quant_backtest", "random", "re", "shutil", "sqlite3", "threading",
                       "time", "types", "typing", "uuid", "zlib"}
