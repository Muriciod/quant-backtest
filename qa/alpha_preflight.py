"""Verificación técnica aislada. No importa el buscador ni construye etiquetas."""
import json
from time import monotonic, process_time

import psutil

from quant_terminal.discovery.adaptive import inputs as original
from quant_terminal.discovery.alpha import contract, inputs


def run():
    t,cpu = monotonic(),process_time()
    contract.read_recipe()
    evidence = inputs.evidence()
    series = original.verified_series()
    proof = original.approved()
    assert len(series)==5 and proof["months"]==360 and evidence["status"]=="completed"
    output = dict(id="ASD-04",status="apto",phase="A/B",protocol=contract.PROTOCOL,
                  recipe=contract.RECIPE_SHA,calibration=inputs.CALIBRATION_SHA,versions=evidence["versions"],
                  source_sha256=proof["source_sha256"],coverage=proof["coverage"],months=proof["months"],
                  enabled=["1h","4h"],labels=False,returns=False,primary="pending",download_bytes=0,
                  active_s=monotonic()-t,cpu_s=process_time()-cpu,
                  peak_bytes=psutil.Process().memory_info().peak_wset)
    with (inputs.RESULTS/"eligibility.json").open("x",encoding="utf8",newline="\n") as f:
        json.dump(output,f,indent=2)
        f.write("\n")
    print(output["months"],output["active_s"],output["cpu_s"],output["peak_bytes"])


if __name__=="__main__":
    run()
