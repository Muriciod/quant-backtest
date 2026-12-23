"""Compila desde la raíz con el Python aislado indicado en la guía de compilación."""
import argparse
import hashlib
from importlib import metadata
import json
from pathlib import Path
import struct
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile

from .library import archive

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "quant_terminal"
ASSETS = ROOT / "build" / "terminal-assets"
VERSION = "0.34.0"


def version_info():
    v = tuple(int(p) for p in VERSION.split(".")) + (0,)
    return f"""VSVersionInfo(ffi=FixedFileInfo(filevers={v}, prodvers={v},
 mask=0x3f, flags=0, OS=0x40004, fileType=1, subtype=0, date=(0,0)),
 kids=[StringFileInfo([StringTable('040904B0', [
 StringStruct('CompanyName', 'Quant Backtest'),
 StringStruct('FileDescription', 'Quant Terminal'),
 StringStruct('FileVersion', '{VERSION}'),
 StringStruct('InternalName', 'QuantTerminal'),
 StringStruct('OriginalFilename', 'QuantTerminal.exe'),
 StringStruct('ProductName', 'Quant Terminal'),
 StringStruct('ProductVersion', '{VERSION}')])]),
 VarFileInfo([VarStruct('Translation',[1033,1200])])])"""


def notices():
    yield "Quant Terminal · Componentes y avisos de terceros"
    yield "Microsoft Edge WebView2 SDK · " + (
        "https://www.nuget.org/packages/Microsoft.Web.WebView2/1.0.3856.49/License\n"
        "El runtime del sistema se distribuye por separado por Microsoft.")
    yield (HERE / "WebView2-LICENSE.txt").read_text(encoding="utf8")
    yield "Python " + sys.version
    yield (Path(sys.base_prefix) / "LICENSE.txt").read_text(encoding="utf8")
    for package in (HERE / "requirements-build.txt").read_text(encoding="utf8").splitlines():
        if "==" not in package:
            continue
        name, version = package.split("==")
        dist = metadata.distribution(name)
        if dist.version != version:
            raise ValueError(f"Se esperaba {package}.")
        yield f"{name} · {version}"
        for file in dist.files or ():
            if ".dist-info/" in str(file) and any(k in str(file).upper() for k in ("LICENSE", "COPYING", "NOTICE")):
                yield file.locate().read_text(encoding="utf8", errors="replace")
        if name == "proxy_tools":
            yield (HERE / "proxy_tools-LICENSE.txt").read_text(encoding="utf8")


def prepare():
    from .discovery.diagnosis import share
    share.archive()
    share.published()
    ASSETS.mkdir(exist_ok=True, parents=True)
    raw = archive(ROOT)
    (ASSETS / "library.json").write_text(json.dumps(raw, ensure_ascii=False, allow_nan=False), encoding="utf8")
    (ASSETS / "version.txt").write_text(version_info(), encoding="utf8")
    (ASSETS / "avisos.txt").write_text("\n\n".join(notices()), encoding="utf8")


def check_bundle(bundle):
    allowed_zip = bundle / "_internal/base_library.zip"
    for file in bundle.rglob("*"):
        if not file.is_file():
            continue
        name = file.name.lower()
        if name in ("btc_usdt_sintetico.csv", "eth_usdt_sintetico.csv"):
            if (file == bundle / "_internal/examples" / name
                    and file.read_bytes() == (ROOT / "examples" / name).read_bytes()):
                continue
        if name in ("coverage.json", "preflight.json") and file.is_relative_to(bundle / "_internal"):
            expected = lab_resources().get(file.relative_to(bundle / "_internal").as_posix())
            if expected and hashlib.sha256(file.read_bytes()).hexdigest() == expected:
                continue
        if file != allowed_zip and (name.endswith((".csv", ".zip", ".npz", ".parquet", ".zst", ".gz", ".pem",
                                                    ".key", ".env", ".jsonl", ".db", ".pfx", ".sqlite",
                                                    ".sqlite3", ".sqlite3-wal", ".sqlite3-shm", ".part"))
                                    or (name.startswith("demo-") and name.endswith(".json"))
                                    or name.endswith((".rest.json", ".checksum"))
                                    or name in ("preferences.json", "live-state.json", "manifest.json", "receipt.json",
                                                "preflight.json", "primary.json", "replica.json", "coverage.json",
                                                "asd-07.json", ".profile")):
            raise ValueError(f"Archivo inesperado en la distribución: {name}")
    files = ["quant_terminal/icon.ico", "library.json", "quant_terminal/ui/index.html", "avisos.txt",
             "webview/lib/Microsoft.Web.WebView2.Core.dll", "webview/lib/Microsoft.Web.WebView2.WinForms.dll",
             "pythonnet/runtime/Python.Runtime.dll", "examples/btc_usdt_sintetico.csv",
             "examples/eth_usdt_sintetico.csv"]
    files += [f"webview/lib/runtimes/win-{arch}/native/WebView2Loader.dll" for arch in ("x64", "x86", "arm64")]
    for path in [bundle / "QuantTerminal.exe", *(bundle / "_internal" / f for f in files)]:
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Recurso requerido ausente: {path.name}")


def check_futures(bundle):
    from .discovery.futures import contract, publication
    for path, expected in (("quant_terminal/discovery/futures/recipe.json",contract.RECIPE_SHA),
                           ("results/discovery-0.28.0/summary.json",publication.SHA)):
        file = bundle/"_internal"/path
        if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Falta o cambió el recurso ASD-02 {file.name}.")


def check_adaptive(bundle):
    from .discovery.adaptive import contract
    for path, expected in (("quant_terminal/discovery/adaptive/recipe.json",contract.RECIPE_SHA),
                           ("results/discovery-0.29.0/eligibility.json",contract.ELIGIBILITY_SHA)):
        file = bundle/"_internal"/path
        if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest()!=expected:
            raise ValueError(f"Falta o cambió el recurso ASD-03 {file.name}.")


def check_alpha(bundle):
    from .discovery.alpha import contract as c, inputs
    inputs.approved()
    for name,expected in (("recipe",c.RECIPE_SHA),("methods",c.RECIPE["methods_sha256"]),
                          ("calibration",c.RECIPE["calibration_sha256"])):
        c.verified(bundle/"_internal/quant_terminal/discovery/alpha"/(name+".json"),expected)
    for name,expected in (("eligibility",inputs.ELIGIBILITY_SHA),("calibration",inputs.CALIBRATION_SHA)):
        c.verified(bundle/"_internal/results/discovery-0.30.0"/(name+".json"),expected)


def check_multi(bundle):
    from .discovery.multi import contract as c
    for folder,files in (("quant_terminal/discovery/multi",c.HASHES),("results/discovery-0.31.0",c.EVIDENCE)):
        for name,expected in files.items():
            c.verified(bundle/"_internal"/folder/(name+".json"),expected)


def diagnosis_resources():
    from .discovery.diagnosis import contract as c, REFERENCE_SHA, share
    return {"quant_terminal/discovery/diagnosis/recipe.json":c.RECIPE_SHA,
            "quant_terminal/discovery/diagnosis/reference.json":REFERENCE_SHA,
            "docs/protocolo-cal-032.md":c.PROTOCOL,
            "docs/protocolo-asd-05.md":share.ASD_PROTOCOL_SHA,
            "results/discovery-0.32.0/audit.json":share.AUDIT_SHA,
            "results/discovery-0.32.0/pilot.json":share.PILOT_SHA,
            "results/discovery-0.32.0/examples.json":share.EXAMPLES_SHA}


def check_diagnosis(bundle):
    for name,expected in diagnosis_resources().items():
        path = bundle/"_internal"/name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
            raise ValueError(f"Falta o cambió el recurso CAL-032 {path.name}.")


def lab_resources():
    from .discovery.lab import calibration34, data, runtime, study
    return {"quant_terminal/discovery/lab/strategy.schema.json":"37ec06a0b5831f70a764bf791fa11f1af573a55e0eefd25f4f027a07ec8e48ee",
            "docs/protocolo-asd-06.md":"a9e6e0268bb84b24f06457e988d2866cfd377bc1deb3d07638e97bef27531888",
            "docs/protocolo-cal-033.md":"26e796d037dff44f84487f4e33e7beef4d4d7088ae86134091e7c2cba4887cdf",
            "results/discovery-0.33.0/coverage.json":data.MANIFEST,
            "results/discovery-0.33.0/calibration.json":runtime.CALIBRATION,
            "docs/protocolo-asd-07.md":study.PROTOCOL_SHA,
            "docs/protocolo-cal-034.md":calibration34.PROTOCOL,
            "results/discovery-0.34.0/preflight.json":study.PREFLIGHT,
            "results/discovery-0.34.0/calibration.json":runtime.PILOT}


def check_lab(bundle):
    for name,expected in lab_resources().items():
        path = bundle/"_internal"/name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
            raise ValueError(f"Falta o cambió el recurso ASD-06 o ASD-07 {path.name}.")


def package(destination):
    bundle = destination / "QuantTerminal"
    check_bundle(bundle)
    check_lab(bundle)
    resources = ["tzdata/zoneinfo/America/New_York", "_sqlite3.pyd", "sqlite3.dll", "quant_terminal/ui/50-agent.js",
                 "sklearn/tree/_tree*.pyd", "scipy/linalg/_fblas*.pyd",
                 "sklearn/ensemble/_hist_gradient_boosting/_predictor*.pyd"]
    resources.extend(p.relative_to(ROOT).as_posix() for p in (HERE/"ui").glob("6*-discovery*"))
    resources.extend(p.relative_to(ROOT).as_posix() for p in (HERE/"ui").glob("7*-night*"))
    resources.extend(p.relative_to(ROOT).as_posix() for p in (HERE/"ui").glob("7*-alpha*"))
    resources.extend(p.relative_to(ROOT).as_posix() for p in (HERE/"ui").glob("7*-multi*"))
    resources.extend(p.relative_to(ROOT).as_posix() for p in (HERE/"ui").glob("8*-diagnosis*"))
    resources.extend(p.relative_to(ROOT).as_posix() for p in (HERE/"ui").glob("8[3-6]-*"))
    for resource in resources:
        if not any(p.is_file() and p.stat().st_size for p in (bundle/"_internal").glob(resource)):
            raise ValueError(f"Quant Terminal requiere {resource}.")
    (bundle / "LEEME.txt").write_text(
        "Quant Terminal " + VERSION + " · Windows x64\n\n"
        "1. Extraé la carpeta completa. Dejá el ejecutable junto a la carpeta _internal.\n"
        "2. Abrí QuantTerminal.exe con doble clic. Requiere WebView2 Runtime y .NET Framework 4.6.2 o posterior.\n"
        "3. Para ASD-07 elegí Research Lab > Futuros reales > Procesamiento local > Deep Research (8 h).\n"
        "   Presioná INICIAR INVESTIGACIÓN ADAPTATIVA y confirmá. Se usan los datos locales de QuantBacktest/ASD-06/frames.\n"
        "   Para trabajar en segundo plano elegí Minimizar y continuar. Pausar permite reanudar desde Historial.\n"
        "   Usá Abrir carpeta de resultados. Compartí solo el resumen. Conservá el diario y el ZIP privado.\n"
        "   En Discovery Lab > Diagnóstico del investigador elegí Abrir diagnóstico para ver CAL-032.\n"
        "   Seguir una señal explica el descarte. Exportar ZIP compacto genera el informe para compartir.\n"
        "   La reserva nocturna de CAL-032 ya se consumió. Research Lab > Diagnóstico muestra CAL-033 y CAL-034.\n"
        "   La evaluación final ficticia es independiente. Las decisiones de ASD-06 se conservan en Historial.\n"
        "   Historial ASD-05 > Auditar lee resultados anteriores de Multi-Strategy Alpha Discovery.\n"
        "   Iniciar Deep Research pertenece a otra campaña y no es necesario para auditar.\n"
        "   Los historiales de Alpha Discovery V2 e Investigación nocturna conservan ASD-04 y ASD-03.\n"
        "4. Para ASD-07 dejá la PC encendida y sin suspensión. Mantené abierta o minimizada la ventana.\n"
        "   Si pausaste, abrí el mismo EXE y usá Research Lab > Historial. Cancelar es definitivo.\n"
        "   El informe local y los originales son privados. Revisá informe.md antes de compartirlo.\n"
        "5. Ver investigación ASD-02 abre el estudio cerrado. Decisiones permite revelar el desenlace.\n"
        "6. En Agente IA > Demostración podés iniciar otra simulación separada con capital ficticio.\n"
        "7. Configuración incluye la guía. F1 abre el glosario. Funciona sin instalar Python ni usar Internet.\n"
        "8. Solo para replicar ASD-01 se necesitan los CSV originales de contado de BTC y ETH de 2022.\n"
        "   Si ya los tenés, elegí la raíz de Quant Backtest en Datos > Localizar carpetas.\n\n"
        "9. Los históricos ASD-05, ASD-04, ASD-03 y ASD-02 requieren los originales y el manifiesto de ASD-02\n"
        "   en QuantBacktest\\ASD-02\\data dentro de tu carpeta de usuario. La aplicación no los descarga.\n"
        "   ASD-05 también necesita la carpeta QuantBacktest/ASD-05/data de tu perfil.\n"
        "   El informe de ASD-02 y las simulaciones ficticias funcionan sin esos archivos.\n\n"
        "Los experimentos son exploratorios. Pueden terminar sin candidatos. No habilitan el agente.\n"
        "El cálculo local no usa consultas a Codex. La CLI requiere compatibilidad, aislamiento y autorización.\n"
        "La conexión pública del monitor solo se activa al confirmar su demostración.\n"
        "El observador es descriptivo. Paper Trading sobre mercados reales sigue pendiente de habilitación científica.\n"
        "Esta aplicación no opera con dinero real. No hay una ventaja económica confirmada.\n"
        "Avisos de terceros en _internal\\avisos.txt.\n", encoding="utf-8-sig")
    target = destination / f"QuantTerminal-{VERSION}-windows-x64.zip"
    with ZipFile(target, "x", ZIP_DEFLATED, compresslevel=6) as z:
        for path in sorted(bundle.rglob("*")):
            if path.is_file():
                z.write(path, path.relative_to(destination))
    with target.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    target.with_suffix(".zip.sha256").write_text(f"{digest}  {target.name}\n", encoding="ascii")
    print(target, target.stat().st_size, digest)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dist", default=ROOT / "dist", type=Path)
    args = parser.parse_args()
    destination = args.dist.resolve()
    if (destination / "QuantTerminal").exists() or any(destination.glob("QuantTerminal-*.zip*")):
        raise SystemExit("Elegí una carpeta de destino nueva mediante --dist.")
    if sys.platform != "win32" or struct.calcsize("P") != 8:
        raise SystemExit("Se requiere Python de 64 bits en Windows.")
    prepare()
    subprocess.run([sys.executable, "-m", "PyInstaller", "--clean", "--distpath", str(destination),
                    str(HERE / "QuantTerminal.spec")], cwd=ROOT, check=True)
    check_futures(destination/"QuantTerminal")
    check_adaptive(destination/"QuantTerminal")
    check_alpha(destination/"QuantTerminal")
    check_multi(destination/"QuantTerminal")
    check_diagnosis(destination/"QuantTerminal")
    package(destination)


if __name__ == "__main__":
    main()
