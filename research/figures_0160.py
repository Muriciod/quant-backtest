"""Lámina SVG regenerable desde los resúmenes publicados, sin datos de mercado."""
import argparse
from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd


def render(folder):
    def read(name):
        return pd.read_csv(folder/f"{name}_summary.csv")
    pop, test = read("population"), read("evaluation")
    bench = read("benchmark").set_index("model")
    f = bench.loc["score"]
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 1400" width="1120" height="1400">',
             '<title>FPR-01 · Señal, estabilidad y costos por nominal</title>',
             '<rect width="1120" height="1400" fill="#f4f6f5"/>',
             '<g font-family="Segoe UI,Arial,sans-serif" fill="#132e3b">']

    def label(x, y, value, size=16, weight=400, anchor="start", color="#132e3b"):
        parts.append(f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" '
                     f'font-size="{size}" font-weight="{weight}">{escape(str(value))}</text>')

    def panel(i, title, subtitle):
        x, y = 24 + i % 2 * 544, 106 + i // 2 * 309
        parts.append(f'<g transform="translate({x} {y})"><rect width="528" height="293" '
                     'rx="10" fill="white"/>')
        label(21, 34, title, 21, 650)
        label(21, 58, subtitle, 15, color="#526873")

    def bars(names, values):
        values = list(values)
        lo, hi = min(0, *values), max(0, *values)
        scale = 264/(hi-lo or 1)
        zero = 153-lo*scale
        step = 202/len(values)
        parts.append(f'<path d="M{zero:.2f} 74v203" stroke="#b5c5c9"/>')
        for k, (name, v) in enumerate(zip(names, values, strict=True)):
            y = 74+(k+.5)*step
            left = min(zero, zero+v*scale)
            color = "#087e78" if v >= 0 else "#bb4933"
            label(21, y+5, name, 15)
            parts.append(f'<rect x="{left:.2f}" y="{y-7:.2f}" width="{abs(v)*scale:.2f}" '
                         f'height="14" fill="{color}" rx="2"/>')
            label(505, y+5, f"{v:+.2f}".replace(".", ","), 16, 600, "end")
        parts.append("</g>")

    label(25, 40, "FPR-01   /   Presión agresiva y respuesta del precio", 28, 700)
    label(26, 74, "Perpetuos USDT    ·    5 minutos    /    Horizonte de 30 minutos    ·    Valores en puntos básicos salvo frecuencia", 18)
    panel(0, "Distribución de F", "Trimestre completo · Porcentaje en intervalos de 0,05")
    counts = pop[pop.axis == "bin"].set_index("group").n
    frequencies = [100*counts.get(str(i), 0)/counts.sum() for i in range(40)]
    for i, v in enumerate(frequencies):
        h = v/max(frequencies)*149
        parts.append(f'<rect x="{35+11.5*i}" y="{240-h:.2f}" width="10" height="{h:.2f}" '
                     'fill="#206883"/>')
    for i, name in enumerate(["−1", "−0,5", "0", "0,5", "1"]):
        label(35+i*115, 265, name, 15, anchor="middle")
    label(33, 103, f"Máximo {max(frequencies):.1f} %".replace(".", ","), 15, 600)
    parts.append('<path d="M35 240h460" stroke="#b5c5c9"/></g>')
    panel(1, "Retorno a 30 min por quintil", "Diciembre y enero · Límites fijados en noviembre")
    bars(["Q1  Bajo", "Q2", "Q3", "Q4", "Q5  Alto"], test[test.axis == "quintile"].y)
    panel(2, "Presión y movimiento simultáneo", "Trimestre · Delta por intervalo y cambio medio de la vela")
    bars([f"{i/10:.1f} a {(i+2)/10:.1f}".replace(".", ",") for i in range(-10, 10, 2)],
         pop[pop.axis == "pressure"].move)
    panel(3, "Bruto por contrato", "Diciembre y enero · Ponderado por intensidad")
    symbols = test[test.axis == "symbol"]
    bars(symbols.group.str.replace("USDT", ""), symbols.gross)
    panel(4, "Bruto por mes UTC", "Noviembre forma parte del ajuste inicial")
    bars(["Nov 2023", "Dic 2023", "Ene 2024"], pop[pop.axis == "month"].gross)
    panel(5, "Bruto por tendencia de BTC", "Diciembre y enero · Clasificación al abrir cada día")
    trends = test[test.axis == "trend"]
    names = {"bear":"Bajista", "bull":"Alcista", "sideways":"Lateral"}
    bars([f"{names[r.group]} · {r.days} d" for r in trends.itertuples()], trends.gross)
    panel(6, "Exposiciones de referencia", "Diciembre y enero · Bruto por nominal desplegado")
    bars(["Sin posición", "Media", "Delta", "−Delta", "Momentum", "Reversión", "FPR-01"], bench.gross)
    panel(7, "Efecto de los costos", "Diciembre y enero · Neto teórico por escenario")
    bars(["Bruto", "Tarifa + fund.", "Base", "Estrés"], f[["gross", "after", "base", "stress"]])
    label(25, 1372, "Los dos intervalos extremos de delta tienen 2 y 5 observaciones. Precios de cierre teóricos, sin ejecución verificada.", 17)
    parts.append("</g></svg>")
    return "\n".join(parts)+"\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.output.open("x", encoding="utf-8", newline="\n") as out:
        out.write(render(args.folder))
