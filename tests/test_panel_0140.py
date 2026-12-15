import base64
import gzip
import json
import pandas as pd
from research.panel_0140 import pack


def test_embedded_session_is_reproducible_and_nulls_are_preserved():
    a=pd.DataFrame(dict(width=[1,5,15],minute=[0]*3,oi=[None,200,210]))
    b=pd.DataFrame(dict(minute=[0],price=[12.5],buy=[3.1],sell=[5.0]))
    blob=pack(a,b)
    assert blob==pack(a,b)
    x=json.loads(gzip.decompress(base64.b64decode(blob)))
    assert x["bars"]["data"][0][-1] is None
    assert x["levels"]==[[0,12.5,3.1,5.0]]
