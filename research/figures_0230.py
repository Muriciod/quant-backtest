"""Gráficos SVG a partir de resúmenes públicos, sin series de mercado."""
import argparse
import csv
from pathlib import Path


def rows(path):
    with path.open(encoding="utf8", newline="") as source:
        return list(csv.DictReader(source))


def save(path, title, height, elements):
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1060 {height}" role="img">',
           f'<title>{title}</title>', '<rect width="100%" height="100%" fill="#f7f9fc"/>',
           '<g font-family="Segoe UI, sans-serif" fill="#172f49" font-size="15">',
           f'<text x="24" y="38" font-size="24" font-weight="bold">{title}</text>']
    path.write_text("\n".join(svg+elements+["</g></svg>"])+"\n", encoding="utf8", newline="\n")


def calibration(folder, output):
    names = dict(shared="Reloj común", clusters="Día y semana", cross="Factor común",
                 ar="AR(1)", overlap="Solapamiento", t3="Student t₃", vol="Cambio de escala",
                 persistent="Deriva persistente")
    methods = {"plan": ("Plan normal", "#1054a1"), "mbb7": ("Bloques de 7 días", "#007465"),
               "naive": ("Independencia ingenua", "#b84a17")}
    elements = []
    for i, (label, color) in enumerate(methods.values()):
        elements.append(f'<text x="{25+205*i}" y="72" fill="{color}" font-weight="bold">● {label}</text>')
    elements.append('<text x="675" y="72">Trazo horizontal · IC Monte Carlo del 95 %</text>')
    axes = [("false_excess", "Falsos positivos del exceso", .5, .05),
            ("cover_excess", "Cobertura del exceso", 1, .9),
            ("power_mde", "Potencia conjunta a 17,87 pb", 1, .8)]
    for i, (_, label, limit, ref) in enumerate(axes):
        x = 180 + 290*i
        elements.append(f'<text x="{x}" y="115" font-weight="bold">{label}</text>')
        for p in (0, ref, limit):
            a = x+245*p/limit
            elements += [f'<path d="M{a} 149v480" stroke="{("#708199" if p == ref else "#d1dbe5")}" stroke-dasharray="4 3"/>',
                         f'<text x="{a}" y="140" text-anchor="middle" font-size="12">{p:.0%}</text>']
    for row in rows(folder/"calibration/calibration_summary.csv"):
        key = row["scenario"]
        y = 165 + 60*list(names).index(key) + 14*list(methods).index(row["method"])
        color = methods[row["method"]][1]
        if row["method"] == "plan":
            elements.append(f'<text x="24" y="{y+19}">{names[key]}</text>')
        for i, (metric, _, limit, _) in enumerate(axes):
            x, lo, hi = [180+290*i+245*float(row[metric+s])/limit for s in ("", "_lo", "_hi")]
            elements += [f'<path d="M{lo} {y}H{hi}" stroke="{color}" stroke-width="3"/>',
                         f'<circle cx="{x}" cy="{y}" r="4" fill="{color}"><title>{float(row[metric]):.2%}</title></circle>']
    elements.append('<text x="24" y="660">2.000 paneles por escenario · Guías del 5 %, 90 % y 80 %. La potencia pierde valor si el error excede el nominal.</text>')
    save(output/"calibracion-0.23.0.svg", "Cuándo falla la planificación de potencia", 682, elements)


def reuse(folder, output):
    colors = {"E": "#24538a", "D": "#667483", "V": "#6441a5", "R": "#a84429", "T": "#486879", "P": "#006e61"}
    elements = ['<text x="24" y="71">E Exploración   ·   V Validación interna   ·   R Reutilización directa   ·   P Preflight   ·   D Diagnóstico   ·   T Técnico</text>']
    years = [str(y) for y in range(2017, 2025)] + ["2026"]
    for i, year in enumerate(years):
        elements.append(f'<text x="{447+i*67}" y="108" text-anchor="middle">{year}</text>')
    for j, row in enumerate(rows(folder/"reuse.csv")):
        y = 120+27*j
        label = {"0.3.0": "Seis reglas clásicas", "0.4.0": "Seis reglas y referencias",
                 "0.6.0": "Tres preflights y presión"}.get(row["version"], row["ids"])
        elements.append(f'<text x="24" y="{y+17}">{row["version"]} · {label}</text>')
        for i, year in enumerate(years):
            x, code = 447+i*67, row[year]
            elements.append(f'<rect x="{x-30}" y="{y}" width="60" height="23" rx="3" fill="{colors.get(code, "#e5ebf3")}"/>')
            if code in colors:
                elements.append(f'<text x="{x}" y="{y+17}" fill="white" text-anchor="middle">{code}</text>')
    elements.append('<text x="24" y="775">Uso parcial o total por año · 2025 reservado y omitido · 2026 solo pilotos · Ninguna confirmación independiente</text>')
    save(output/"reutilizacion-0.23.0.svg", "Qué años ya se usaron en cada investigación", 798, elements)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    base = Path("results/research-audit-0.23.0")
    calibration(base, args.output)
    reuse(base, args.output)
