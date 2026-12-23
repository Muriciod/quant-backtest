from pathlib import Path

import pytest

from quant_terminal.build import ROOT, VERSION, check_bundle
from quant_backtest import __version__


def test_package_requires_all_webview_paths_and_not_just_x64(tmp_path):
    assert __version__ == VERSION
    for part in ("QuantTerminal.exe", "_internal/quant_terminal/icon.ico", "_internal/library.json",
                 "_internal/quant_terminal/ui/index.html", "_internal/webview/lib/Microsoft.Web.WebView2.Core.dll",
                 "_internal/webview/lib/Microsoft.Web.WebView2.WinForms.dll",
                 "_internal/pythonnet/runtime/Python.Runtime.dll", "_internal/avisos.txt"):
        p = tmp_path / part
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"sample")
    for asset in ("btc", "eth"):
        name = Path("examples") / f"{asset}_usdt_sintetico.csv"
        (tmp_path / "_internal" / name.parent).mkdir(exist_ok=True)
        (tmp_path / "_internal" / name).write_bytes((ROOT / name).read_bytes())
    for machine in ("win-x64", "win-x86", "win-arm64"):
        with pytest.raises(ValueError, match="WebView2Loader"):
            check_bundle(tmp_path)
        p = tmp_path / "_internal/webview/lib/runtimes" / machine / "native/WebView2Loader.dll"
        p.parent.mkdir(parents=True)
        p.write_bytes(b"loader")
    check_bundle(tmp_path)
    for filename in ["otro.csv", "registro.zst", "api.key", "historico.zip", "live-state.json", "coverage.json", "ETH-2023-1.npz"]:
        p = tmp_path / filename
        p.write_bytes(b"file")
        with pytest.raises(ValueError, match="inesperado"):
            check_bundle(tmp_path)
        p.unlink()
