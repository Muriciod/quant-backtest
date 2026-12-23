"""Índice documental. Las tarjetas conservan el texto y las unidades de las fuentes."""
import base64
import csv
import json
import re
import sys
from functools import lru_cache
from hashlib import sha256
from html import escape
from pathlib import Path

# Los ejemplos de aprendizaje complementan el registro, sin cambiar sus decisiones.
GROUPS = [
    ("Motor", "Demostración", "fixture-btc fixture-eth", "El ejemplo sirve para aprender a leer una simulación con precios ficticios."),
    ("Motor", "Validación", "historical", "Se comprobó la contabilidad de órdenes y posiciones con precios históricos."),
    ("Indicadores", "Tendencia", "ema_crossover donchian macd momentum", "Seguir el movimiento del precio no dejó una ventaja confirmada."),
    ("Indicadores", "Reversión", "bollinger rsi", "Apostar por la vuelta a un nivel habitual produjo pérdidas en las pruebas."),
    ("Flujo ejecutado", "Reversión", "pressure OFA-01", "El flujo vendedor por sí solo no bastó para anticipar un rebote rentable."),
    ("Factibilidad", "Eventos", "compression session strength", "Faltaban observaciones o activos para hacer una prueba fiable."),
    ("Precio intradía", "Tendencia", "A C D0 D", "Los costos y el resultado neto impidieron respaldar esta regla de entrada."),
    ("Precio intradía", "Reversión", "B", "El giro después de superar un nivel dejó pérdidas en los dos activos."),
    ("Precio intradía", "Diagnóstico", "D-entry D-exit", "Se separaron las entradas de la gestión de salidas. La familia quedó archivada."),
    ("Financiación", "Reversión", "FRC-01 FRC-02", "La financiación de contratos perpetuos no aportó una ventaja consistente después de costos."),
    ("Fuerza relativa", "Tendencia", "CSM-01", "La media neta fue positiva, pero la incertidumbre también admitía pérdidas."),
    ("Financiación", "Cobertura", "CAR-01", "Cobrar financiación con una cobertura no demostró una ganancia fiable."),
    ("Flujo ejecutado", "Validación", "micro", "Se comprobó cómo se registran las transacciones que ya ocurrieron."),
    ("Flujo ejecutado", "Reversión", "FPR-01", "La respuesta del precio al flujo de operaciones no alcanzó para pagar los costos."),
    ("Libro de órdenes", "Validación", "L2-history L2-live L2-storage L2-clock", "Estas pruebas midieron la calidad de la captura, el reloj o la reproducción del libro."),
    ("Libro de órdenes", "Eventos", "L2I-01", "La calidad y cobertura necesarias siguen pendientes. No se inició la campaña."),
    ("Entre mercados", "Tendencia", "CML-01", "Que dos monedas se muevan juntas no implica que BTC permita anticipar un movimiento rentable."),
    ("Interés abierto", "Eventos", "OI-01", "La comprobación previa detuvo el estudio antes de medir retornos posteriores."),
]

PAUSES = {
    "DES-01": "Cuando se liberan monedas, sus dueños pueden venderlas o guardarlas. Faltaba saber qué fechas conocía el mercado en ese momento.",
    "VEN-01": "Faltaban los precios de cada contrato con vencimiento y las garantías exigidas para mantenerlo abierto.",
    "MON-01": "Para saber si una noticia sorprendió al mercado, necesitamos conocer qué se esperaba justo antes del anuncio. Faltaba ese registro.",
}

# Solo documentos publicados hasta 0.24.0 y guías locales revisadas.
ANNEXES = {
    "guia-asd-07", "protocolo-asd-07", "protocolo-cal-034", "validacion-cal-034", "diagnostico-asd-06",
    "factibilidad-asd-07", "preflight-asd-07", "qa-asd-07", "codex-cli-034", "auditoria-asd-06",
    "guia-asd-06", "protocolo-asd-06", "protocolo-cal-033", "validacion-cal-033", "auditoria-cal-032",
    "reglas-asd-06", "preflight-asd-06", "qa-asd-06", "codex-cli-033",
    "guia-cal-032", "protocolo-cal-032", "auditoria-asd-05", "diagnostico-cal-032", "validacion-cal-032",
    "multi-strategy-user-guide",
    "guia-investigacion-nocturna", "alpha-discovery-v2-user-guide",
    "aclaraciones-0.15.0", "activos-0.12.0", "addenda-carry-0.13.0", "almacenamiento-0.20.0",
    "calidad-0.15.0", "calidad-temporal-0.20.0", "continuidad-0.20.0", "datos-0.7.0",
    "economia-0.21.0", "factibilidad-0.22.0", "feasibility-0.24.0", "mercados-0.8.0",
    "microestructura-0.14.0", "plan-0.1.0", "plan-0.2.0", "presupuesto-0.22.0",
    "protocolo-futuro-2025", "quant-terminal-user-guide", "research-audit", "research-policy",
    "sizing-0.4.0", "statistical-calibration", "tecnica-0.13.0", "tooling-audit",
}

PANELS = {
    "costos-0.8.0.html": ("Costos de ejecución", "docs/costos-0.8.0.html",
                          "9281d907a68693abf5c2e122103c437bcd1d14430e8a5719b2e262b104c4ce62"),
    "momentum-0.12.0.html": ("Fuerza relativa", "docs/momentum-0.12.0.html",
                             "6a234bcb69f07bd0b9d173efdebb16fb8741320031546acc98cb27b6efa6a3e1"),
    "carry-0.13.0.html": ("Cobertura y financiación", "results/carry-0.13.0/carry.html",
                          "3726f95864c72391ccef403dcd99afd52b23bbb86810151ce34b5d84e9a28a25"),
    "ofa-0.15.0.html": ("Absorción del flujo", "docs/ofa-0.15.0.html",
                        "0be7e0a31155fee7538b75667e01406b8f14e89d2d2f70d7b416bde0210000ba"),
}
FIGURES = {
    "flow-0.16.0": "Flujo ejecutado y costos",
    "disponibilidad-recursos-0.20.0": "Disponibilidad de recursos",
    "disponibilidad-recursos-postsync-0.20.0": "Recursos después de sincronizar",
    "leadlag-0.21.0": "Transmisión entre mercados",
    "oi-0.22.0": "Interés abierto y viabilidad",
    "reutilizacion-0.23.0": "Reutilización de muestras",
    "calibracion-0.23.0": "Calibración estadística",
}


def _csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _studies(root):
    results = root / "results"
    studies = _csv(results / "research-audit-0.23.0/hypotheses.csv")
    labels = {key: (family, kind, lesson) for family, kind, keys, lesson in GROUPS for key in keys.split()}
    for row in studies:
        row["family"], row["kind"], row["lesson"] = labels[row["id"]]
        row["symbols"] = (["BTC", "ETH", "NEAR", "AVAX", "LINK"]
                          if "cinco" in row["assets"] or row["id"] == "CSM-01"
                          else re.findall("BTC|ETH|NEAR|AVAX|LINK", row["assets"]))
    for r in _csv(results / "feasibility-0.24.0/decision_matrix.csv"):
        symbols = [] if r["id"] == "DES-01" else ["BTC"]
        studies.append(dict(id=r["id"], version="0.24.0", mechanism=r["mecanismo"],
                            symbols=symbols, assets="BTC" if symbols else "Emisores sin universo definido",
                            horizon=r["horizonte_ilustrativo"] + " (ilustrativo)",
                            period="Revisión documental", category="NO-GO", original_decision=r["decision"],
                            limits=r["impedimentos"], kind=r["linea"], family="Factibilidad",
                            power=r["factibilidad_estadistica"], gross="", net="", unit_scope="",
                            costs=r["costos_equilibrio_pb_base_adverso"] + " (supuesto, pb)",
                            lesson=PAUSES[r["id"]], reopening=r["condicion_reapertura"]))
    return studies[::-1]


def render(source, allowed):
    """Solo Markdown de la distribución. Sin HTML crudo, navegación, recursos remotos o archivos libres."""
    from markdown_it import MarkdownIt

    def link_open(self, tokens, i, *args):
        target = (tokens[i].attrGet("href") or "").split("#")[0].removeprefix("./")
        if target in allowed:
            return f'<button class="doc-link" data-doc="{escape(target, quote=True)}">'
        return '<button disabled class="doc-ref" title="Referencia fuera de la biblioteca local">'

    def image(self, tokens, i, *args):
        token = tokens[i]
        src = token.attrGet("src")
        label = escape(token.content or "Ver gráfico")
        if src in allowed:
            return f'<button class="doc-link" data-doc="{escape(src, quote=True)}">{label}</button>'
        return label

    md = MarkdownIt("default", {"html": False, "linkify": False, "typographer": False})
    md.add_render_rule("link_open", link_open)
    md.add_render_rule("link_close", lambda *_: "</button>")
    md.add_render_rule("image", image)
    return md.render(source)


def _panel(root, name):
    _, path, digest = PANELS[name]
    try:
        file = root / path
        if file.resolve(strict=True) == file.absolute() and file.stat().st_size < 5_000_000:
            with file.open("rb") as source:
                data = source.read(5_000_000)
            if sha256(data).hexdigest() == digest:
                return data.decode("utf-8")
    except OSError:
        pass
    raise ValueError("El panel local falta o cambió su huella. Podés consultar el informe de la versión.")


def _doc(name, title, kind, body=None):
    ver = re.search(r"0\.\d+\.\d+", name)
    return dict(id=name, title=title, kind=kind, version=ver[0] if ver else "", body=body)


@lru_cache(maxsize=1)
def archive(root: Path):
    # Compilar desde las fuentes de la entrega. No indexar la carpeta elegida por el usuario.
    if getattr(sys, "frozen", False):
        return json.loads((root / "library.json").read_text(encoding="utf8"))
    docs = root / "docs"
    reports = {f"informe-0.{n}.0" for n in range(2, 25)}
    protocols = {f"protocolo-0.{n}.0" for n in range(3, 24) if n not in (15, 19, 20)}
    titles = ANNEXES | reports | protocols | {"informe-0.4.1", "protocolo-0.4.1"}
    texts = {f.name: f.read_text(encoding="utf-8-sig") for f in sorted(docs / (k+".md") for k in titles)}
    allowed = set(texts) | {f + ".svg" for f in FIGURES} | set(PANELS)
    files = {}
    for key, source in texts.items():
        kind = "informe" if key.startswith("informe-") else "protocolo" if key.startswith("protocolo-") else "guía"
        title = source.splitlines()[0].lstrip("# ").replace("**", "")
        files[key] = _doc(key, title, kind, render(source, allowed))
    for stem, title in FIGURES.items():
        key = stem + ".svg"
        data = base64.b64encode((docs / key).read_bytes()).decode("ascii")
        files[key] = _doc(key, title, "gráfico", "data:image/svg+xml;base64," + data)
    for key, (title, _, _) in PANELS.items():
        body = _panel(root, key) if key.startswith(("costos-", "momentum-")) else None
        files[key] = _doc(key, title, "panel", body)
    return {"studies": _studies(root), "documents": files}


def index(raw):
    return {"studies": raw["studies"], "documents": [
        {k: v for k, v in doc.items() if k != "body"} for doc in raw["documents"].values()
    ]}


def document(raw, project, key):
    item = raw["documents"].get(key)
    if item is None:
        raise ValueError("Documento fuera de la biblioteca.")
    if item["body"] is None:
        return item | {"body": _panel(project, key)}
    return item
