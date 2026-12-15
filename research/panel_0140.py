"""Empaquetar un visor autónomo. Una sesión descomprimida a la vez en el navegador."""
import argparse
from base64 import b64encode
from gzip import GzipFile
from io import BytesIO
import json
from pathlib import Path

import pandas as pd


def pack(features, levels):
    bars = features.to_json(orient="split", index=False, double_precision=12)
    prices = levels[["minute","price","buy","sell"]].to_json(orient="values",double_precision=8)
    payload = '{"bars":'+bars+',"levels":'+prices+'}'
    buf = BytesIO()
    with GzipFile(fileobj=buf,mode="wb",mtime=0,compresslevel=4) as f:
        f.write(payload.encode("utf8"))
    return b64encode(buf.getvalue()).decode("ascii")


def build(folder, dest):
    if dest.exists():
        raise FileExistsError(dest)
    features = pd.read_csv(folder/"features.csv")
    columns = ["symbol","day","width","minute","price","buy","sell"]
    sessions = {}
    # Los niveles de un minuto bastan para reagrupar una vela seleccionada.
    with pd.read_csv(folder/"footprint.csv.gz",usecols=columns,chunksize=100000) as reader:
        frames = [chunk.loc[chunk.width==1,columns].copy() for chunk in reader]
    levels = pd.concat(frames,ignore_index=True)
    for (symbol, day), bars in features.groupby(["symbol","day"], sort=False):
        subset = levels[(levels.symbol==symbol)&(levels.day==day)]
        if len(bars)!=1824 or subset.minute.nunique()!=1440:
            raise ValueError("sesión incompleta")
        sessions[symbol+"/"+day] = pack(bars,subset)
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf8")
    html = template.replace("__SESSIONS__",json.dumps(sessions,separators=(",",":")))
    with dest.open("x",encoding="utf8",newline="\n") as out:
        out.write(html)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    parser.add_argument("dest",type=Path)
    args = parser.parse_args()
    build(args.folder,args.dest)
