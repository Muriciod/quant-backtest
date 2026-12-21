"""Las huellas se obtuvieron en 50814b7, antes de escribir el nuevo buscador."""
from collections import Counter
from pathlib import Path

import pytest
from threadpoolctl import threadpool_limits

from quant_terminal.discovery import diagnosis
from quant_terminal.discovery.config import digest
from quant_terminal.discovery.multi import calibration, composer, contract, search, synthetic


def test_reference_blocks_a_changed_dependency(tmp_path):
    manifest = diagnosis.verify_reference()
    for name in manifest["files"]:
        src = Path(name)
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(src.read_bytes())
    (tmp_path / "quant_terminal/discovery/multi/search.py").write_bytes(b"# altered")
    with pytest.raises(ValueError, match="search.py"):
        diagnosis.verify_reference(tmp_path)


def test_original_selector_and_outer_decisions_match_before_edits():
    manifest = diagnosis.verify_reference()
    spec = contract.experiment(dict(source="synthetic", scenario="both", seed=3050100), "test")
    frames = synthetic.frames(spec)

    def panel(end):
        return composer.Panel({s: {k: a[:end*60//s] for k, a in f.items()} for s, f in frames.items()})

    bounds = [contract.windows("demo", k)[-1] for k in range(3)]
    stats = Counter()
    with threadpool_limits(limits=1):
        selected, details = zip(*(calibration._select(panel(a), spec, k, stats)
                                  for k, (a, _) in enumerate(bounds)), strict=True)
        rows = [search.external(panel(b), spec, k, r["primary"], stats, False)
                for k, ((_, b), r) in enumerate(zip(bounds, selected, strict=True))]
    assert [d["signature"] for d in details] == manifest["fixtures"]["both"]["interior"]
    assert digest(rows) == manifest["fixtures"]["both"]["exterior"]
    assert [d["trials"] for d in details] == [20, 20, 20]
    assert [d["proposals"] for d in details] == [20, 21, 21]
    decision = search.decision(rows)
    assert decision["cash"] == 2 and not decision["candidate"]
