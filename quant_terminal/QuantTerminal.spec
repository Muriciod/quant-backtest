# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path

root = Path(SPECPATH).parent
app = root / "quant_terminal"
assets = root / "build" / "terminal-assets"
files = [(app / "ui", "quant_terminal/ui"), (app / "icon.ico", "quant_terminal"),
         (assets / "library.json", "."), (assets / "avisos.txt", ".")]
files += [(root / "examples" / f"{coin}_usdt_sintetico.csv", "examples") for coin in ("btc", "eth")]
files += [(app / "discovery/futures/recipe.json", "quant_terminal/discovery/futures"),
          (root / "results/discovery-0.28.0/summary.json", "results/discovery-0.28.0")]
files += [(app / "discovery/adaptive/recipe.json", "quant_terminal/discovery/adaptive"),
          (root / "results/discovery-0.29.0/eligibility.json", "results/discovery-0.29.0")]
files += [(app / "discovery/alpha" / name, "quant_terminal/discovery/alpha")
          for name in ("recipe.json", "methods.json", "calibration.json")]
files += [(root / "results/discovery-0.30.0" / name, "results/discovery-0.30.0")
          for name in ("eligibility.json", "calibration.json")]

files += [(app / "discovery/multi" / name, "quant_terminal/discovery/multi")
          for name in ("recipe.json", "grammar.json", "margin.json")]
files += [(root / "results/discovery-0.31.0" / name, "results/discovery-0.31.0")
          for name in ("eligibility.json", "calibration.json", "benchmark.json", "plan.json")]
files += [(app / "discovery/diagnosis" / name, "quant_terminal/discovery/diagnosis")
          for name in ("recipe.json", "reference.json")]
files += [(root / "results/discovery-0.32.0" / name, "results/discovery-0.32.0")
          for name in ("audit.json", "pilot.json", "examples.json")]
files += [(app / "discovery/lab/strategy.schema.json", "quant_terminal/discovery/lab")]
files += [(root / "results/discovery-0.33.0" / name, "results/discovery-0.33.0")
          for name in ("coverage.json", "calibration.json")]
files += [(root / "results/discovery-0.34.0" / name, "results/discovery-0.34.0")
          for name in ("preflight.json", "calibration.json")]
files += [(root / "docs" / name, "docs") for name in
          ("protocolo-asd-05.md", "protocolo-cal-032.md", "protocolo-asd-06.md", "protocolo-cal-033.md",
           "protocolo-asd-07.md", "protocolo-cal-034.md")]

a = Analysis(
    [str(app / "__main__.py")],
    pathex=[str(root), str(root / "src")],
    binaries=[],
    datas=[(str(file), path) for file, path in files],
    hiddenimports=["webview.platforms.winforms", "webview.platforms.edgechromium", "clr"],
    hookspath=[], hooksconfig={}, runtime_hooks=[],
    excludes=["tkinter", "PIL", "pytest", "IPython", "notebook", "matplotlib",
              "pyarrow", "markdown_it", "playwright", "webview.platforms.cef",
              "webview.platforms.qt", "webview.platforms.cocoa", "webview.platforms.gtk"],
    noarchive=False,
)

# pywebview 6.2.1 exige los tres directorios de WebView2 incluso en Windows x64.
def required(record):
    name = record[0].replace("\\", "/").lower()
    # El hook recoge incluso ejemplos, archivos de OpenML de prueba y fuentes de Cython.
    if name.startswith("sklearn/"):
        return name.endswith((".pyd", ".dll", ".css", ".js", "/license", "/copyright"))
    return not name.endswith((".jar", "webbrowserinterop.x86.dll"))


pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="QuantTerminal",
          icon=str(app / "icon.ico"), version=str(assets / "version.txt"),
          console=False, debug=False, strip=False, upx=False, uac_admin=False)
coll = COLLECT(exe, list(filter(required, a.binaries)), list(filter(required, a.datas)),
               strip=False, upx=False, name="QuantTerminal")
