"""OI-01. Lámina reproducible a partir del preflight publicado."""
import argparse
import json
from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd

from research.oi_data_0220 import PRIORITY


def render(rows, report):
    counts = report["counts"]
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="830" viewBox="0 0 1100 830">',
             '<title>OI-01 · Frecuencia, controles y potencia de diseño en 2024</title>',
             '<rect width="1100" height="830" fill="#f0f4f5"/>',
             '<g font-family="Segoe UI, Arial, sans-serif" fill="#153447">']

    def label(x, y, text, size=16, weight=400, anchor="start", color="#153447"):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                     f'text-anchor="{anchor}" fill="{color}">{escape(str(text))}</text>')

    def rect(x, y, w, h, color):
        parts.append(f'<rect x="{x}" y="{y}" width="{w:.2f}" height="{h}" fill="{color}" rx="4"/>')

    label(28, 43, "OI-01   /   ¿Cuántas caídas con contracción de OI tienen control?", 28, 700)
    label(28, 76, f"Binance USDⓈ-M   ·   2024   ·   {counts['paired']} pares   ·   "
          f"{counts['groups']} grupos temporales de 8 horas   ·   Sin retornos posteriores", 18)
    rect(24, 103, 1052, 322, "white")
    label(47, 139, "Pares disponibles por mes UTC", 21, 650)
    matrix = rows.pivot(index="symbol", columns="month", values="paired")
    for j, m in enumerate("Ene Feb Mar Abr May Jun Jul Ago Sep Oct Nov Dic".split()):
        label(182+74*j, 174, m, 15, 600, "middle")
    maximum = max(1, rows.paired.max())
    colors = ["#edf3f4", "#c4e1e3", "#86c3c6", "#2e838c", "#125661"]
    for i, s in enumerate(PRIORITY):
        y = 187+45*i
        label(47, y+25, s[:-4], 17, 650)
        for j in range(12):
            n = matrix.at[s, j+1]
            level = round(4*n/maximum)
            rect(148+74*j, y, 68, 39, colors[level])
            label(182+74*j, y+25, n, 17, 600, "middle", "white" if level >= 3 else "#153447")

    rect(24, 448, 551, 318, "white")
    label(47, 486, "Selección por contrato", 21, 650)
    for x, name, color in [(47, "Con control", "#126e75"), (200, "Sin control", "#6d88a1"),
                           (355, "Superpuestos", "#c5793a")]:
        rect(x, 507, 13, 13, color)
        label(x+20, 519, name, 15)
    totals = rows.groupby("symbol")[["joint", "overlap", "paired"]].sum()
    scale = 300/max(1, totals.joint.max())
    for i, s in enumerate(PRIORITY):
        r = totals.loc[s]
        x, y = 116, 547+41*i
        label(47, y+15, s[:-4], 16, 650)
        for v, color in [(r.paired, "#126e75"), (r.joint-r.paired-r.overlap, "#6d88a1"),
                         (r.overlap, "#c5793a")]:
            rect(x, y, scale*v, 18, color)
            x += scale*v
        label(551, y+15, f"{r.paired} de {r.joint}", 16, 500, "end")

    rect(595, 448, 481, 318, "white")
    label(618, 486, "Efecto mínimo detectable", 21, 650)
    label(618, 519, "Cota conjunta de potencia del 80 %   ·   pb", 16)
    values = [20, report["power"]["independent"]["mde_bp"], report["power"]["dependent"]["mde_bp"]]
    for i, (name, v) in enumerate(zip(["Objetivo previo", "Grupos independientes", "Con dependencia"], values)):
        y = 554+69*i
        label(618, y, name, 16, 600)
        if v is None:
            label(1050, y, "Sin pares", 16, 600, "end")
            continue
        label(1050, y, f"{v:.2f} pb".replace(".", ","), 16, 600, "end")
        rect(618, y+11, 432*v/max(filter(None, values)), 15, "#c5793a" if i == 0 else "#126e75")
    label(28, 803, "Cada par enfrenta dos caídas del mismo activo. Los eventos de varios activos pueden pertenecer al mismo grupo.", 16)
    return "\n".join([*parts, "</g></svg>"])+"\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    svg = render(pd.read_csv(args.folder/"counts.csv"), json.loads((args.folder/"preflight.json").read_bytes()))
    with args.output.open("x", encoding="utf-8", newline="\n") as f:
        f.write(svg)
