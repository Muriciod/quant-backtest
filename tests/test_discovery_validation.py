"""Referencias sintéticas fuera del lote de calibración de ASD-01."""
import pytest

from research import discovery_0270 as study
from quant_terminal.discovery.config import SCENARIOS, digest


def test_fixed_family_and_bounds():
    assert len(study.DESIGN) == len(set(study.DESIGN)) == 8*32
    assert all([s for scenario,s in study.DESIGN if scenario == name] == list(range(270100,270132))
               for name in SCENARIOS)
    assert study.wilson(0, 32) == pytest.approx([0, .107179198])
    assert study.wilson(32, 32) == pytest.approx([.892820802, 1])
    assert study.wilson(1, 2) == pytest.approx([.09453121,.90546879])


def test_coverage_uses_one_exterior_and_counts_cash():
    assert study.coverage([0.]*8, 69, "iid", 0) == [0., 0.]
    assert study.coverage([.01]*8, 14, "common", 2) == pytest.approx([.01, .01])
    assert study.coverage([.01,-.01]*4, 14, "common", 2) == pytest.approx([0.,0.])
    with pytest.raises(ValueError):
        study.coverage([.01]*16, 2, "iid", 0)
    with pytest.raises(ValueError):
        study.coverage([0.]*8, 22, "ar", 1)


def test_selection_summary_counts_paths_instead_of_recycled_windows():
    null = dict(scenario="iid", cuts=[
        dict(chosen=None, hit=False, interval=[0.,0.], net=0., eligible=0),
        dict(chosen=2, hit=True, interval=[.001,.01], net=.01, eligible=2),
        dict(chosen=2, hit=False, interval=[-.001,.01], net=.02, eligible=6)])
    fixed = dict(scenario="iid", cuts=[dict(chosen=1, hit=True, interval=[-.01,.01], net=.01, eligible=7)]*3)
    result = study.summary([null, fixed])
    assert result["paths"] == 2 and result["hits"] == 4 and result["cash"] == 1
    assert result["any"] == 2 and result["all"] == result["stable"] == 1
    assert result["coverage"] == pytest.approx(5/6)
    assert result["coverage_se"] == pytest.approx(1/6)
    with pytest.raises(ValueError):
        study.summary([null, fixed | dict(scenario="common")])


def test_complete_selection_path_no_cherry_picking_and_effect_detection():
    from threadpoolctl import threadpool_limits
    import sklearn.ensemble  # Carga OpenMP antes de fijar el límite.
    with threadpool_limits(1):
        signal = study.trajectory("signal", 26998)
        null = study.trajectory("iid", 26998)
    for path in (signal, null):
        assert len(path["cuts"]) == 3 and len(path["hashes"]) == 2
        for fold, cut in enumerate(path["cuts"]):
            assert len(cut["rows"]) == 16 and len(cut["outside"]["windows"]) == 1
            assert [r["rule"]["number"] for r in cut["rows"]] == list(range(1,17))
            assert all(row["stage"] == "internal" and row["fold"] == fold for row in cut["rows"])
            assert cut["outside"]["stage"] == "external"
            candidates = [r for r in cut["rows"] if r["eligible"]]
            candidates.sort(key=lambda r:(-r["score"], r["rule"]["complexity"], r["rule"]["number"]))
            assert cut["chosen"] == (candidates[0]["rule"]["number"] if candidates else None)
            assert cut["hit"] == (cut["chosen"] is not None and candidates[0]["passes"] and cut["outside"]["passes"])
            assert bool(cut["interval"]) == (path is null)
        assert digest(path)
    assert sum(cut["hit"] for cut in signal["cuts"]) > sum(cut["hit"] for cut in null["cuts"])


def test_inspection_reconciles_slots_before_counting_a_path(tmp_path):
    from quant_terminal.discovery.config import canonical
    import zlib
    name, seed = study.DESIGN[0]
    file = tmp_path/f"{name}-{seed}.json.zlib"
    rows = [dict(fold=0, rule=dict(number=i, complexity=1), stage="internal",
                 eligible=True, score=-i, passes=True) for i in range(1,17)]
    wrong = dict(fold=0, rows=rows, chosen=1, hit=True,
                 outside=dict(fold=0, stage="external", passes=True, rule=rows[1]["rule"]))
    file.write_bytes(zlib.compress(canonical(dict(scenario=name,seed=seed,cuts=[wrong]*3)).encode()))
    with pytest.raises(ValueError, match="recuento"):
        list(study.inspect(tmp_path))
    file.write_bytes(zlib.compress(canonical(dict(scenario=name,seed=seed,cuts=[])).encode()))
    with pytest.raises(ValueError, match="corte"):
        list(study.inspect(tmp_path))


@pytest.fixture(scope="module")
def audit_sample():
    from quant_terminal.discovery.data import prepare
    from quant_terminal.discovery.evaluation import internal
    from quant_terminal.discovery.models import grid
    panel = prepare(dict(scenario="signal", seed=26997, models=["logit"], features=["activity"]), None)
    row = internal(panel, 0, grid(panel.config)[0])
    assert row["windows"][0]["trades"]
    return panel, row


def test_audit_recomputes_trades_exposure_and_cash_from_open_prices(audit_sample):
    from research.audit_discovery_0270 import check_row
    panel, row = audit_sample
    checked = check_row(panel, row)
    assert checked["count"] == row["metrics"]["count"]
    assert checked["orders"] == sum(len(s["orders"]) for w in row["windows"]
                                     for s in (w,w["stress"],*w["benchmarks"].values()))


@pytest.mark.parametrize("change", ["reference","fee","quantity","impact","observed","exit","signal",
                                     "net","purge","curve","drawdown","score","eligible","passes","risk"])
def test_audit_exposes_forged_orders_boundaries_or_selection(audit_sample, change):
    from copy import deepcopy
    from research.audit_discovery_0270 import check_row
    panel, original = audit_sample
    row = deepcopy(original)
    w = row["windows"][0]
    if change in ("reference","quantity","fee","impact","observed"):
        w["orders"][0][change] = 0
    elif change in ("exit","signal","net"):
        w["trades"][0][change] += 1
    elif change == "purge":
        w["fit"]["last"][-1] = w["curve"][0][0]
    elif change == "curve":
        w["stress"]["curve"][15][1] += 1.
    elif change == "drawdown":
        w["benchmarks"]["base"]["metrics"]["drawdown"] += .01
    elif change == "risk":
        w["metrics"]["risk"] = not w["metrics"]["risk"]
    elif change == "score":
        row["score"] += .01
    else:
        row[change] = not row[change]
    with pytest.raises(ValueError):
        check_row(panel, row)
