"""Control independiente del universo y de los flujos de cada evento, sin leer la reserva."""

import argparse
from collections import Counter
from datetime import date
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd


def verify(root):
    inputs = root / "inputs"
    records = pd.read_csv(root/"events/signals.csv")
    if records.duplicated(["symbol","signal_bar"]).any():
        raise ValueError("señal duplicada")
    checked = Counter()
    for seg in pd.read_csv(inputs/"segments.csv").itertuples():
        if date.fromisoformat(seg.end)>date(2025,1,1):
            raise ValueError("fecha fuera de muestra")
        path = inputs / seg.file
        if path.parent != inputs or sha256(path.read_bytes()).hexdigest()!=seg.sha256:
            raise ValueError("ruta o hash incorrectos")
        frame = pd.read_csv(path)
        times = pd.to_datetime(frame.timestamp, utc=True)
        expected = pd.date_range(seg.start,seg.end,freq="15min",inclusive="left",tz="UTC")
        if not expected.equals(pd.DatetimeIndex(times)):
            raise ValueError("línea de tiempo irregular")
        # Las cantidades históricas de BTC y ETH se expresan aquí en unidades de 1e-8.
        qty = (frame.volume*1e8).round().astype("int64")
        taker = (frame.taker_buy_base_asset_volume*1e8).round().astype("int64")
        prior = qty.shift().rolling(96).sum()
        raw = (5*taker<=qty) & (96*qty>=prior) & (prior>0)
        rows = records[records.dataset==seg.sha256]
        if frame.timestamp[raw].tolist()!=rows.signal_bar.tolist():
            raise ValueError(f"recuento de señales inconsistente en {seg.file}")
        lookup = dict(zip(frame.timestamp, frame.index))
        used = set()
        for row in rows.to_dict("records"):
            status = row["status"]
            checked[status] += 1
            if status not in ("matched","unmatched"):
                continue
            for prefix in (("", "control_") if status=="matched" else ("",)):
                index = lookup[row[prefix+"signal_bar"]]
                occupied = set(range(index,index+6))
                if used & occupied or index+5 >= len(frame):
                    raise ValueError("solapamiento o censura")
                used.update(occupied)
                if prefix:
                    lag = lookup[row["signal_bar"]]-index
                    if not 6 <= lag <= 2688 or times[index].year != row["year"]:
                        raise ValueError("control inválido")
                entry = frame.open[index+1]
                exit_price = frame.open[index+5]
                if times[index+5].year != row["year"]:
                    raise ValueError("ventana de otro año")
                for name, buy, sell, slip in (("gross",0,0,0), ("base",.001,.0012,.0005),
                                              ("stress",.0025,.0025,.002)):
                    units = (1/(1+buy))/(entry*(1+slip))
                    net = units*exit_price*(1-slip)*(1-sell)
                    if abs((net-1)*10000 - row[prefix+name+"_bp"]) > 1e-8:
                        raise ValueError("retorno incorrecto")
    if sum(checked.values())!=len(records):
        raise ValueError("señales sin origen")
    result = json.loads((root/"events/result.json").read_bytes())
    if result["primary_pairs"] != len(records[(records.year>=2018)&(records.status=="matched")]):
        raise ValueError("muestra incorrecta")
    return dict(checked)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    print(verify(parser.parse_args().root))
