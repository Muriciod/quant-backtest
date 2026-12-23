import numpy as np
from quant_terminal.discovery.lab import calibration as cal


def test_blind_pair_coverage_and_budgets():
    rules = cal.agenda("0.33.0")
    assert len(rules) == len({cal.digest(r) for r in rules}) == 20
    assert len(cal.agenda("human")) == 5
    assert len(cal.CASES) == 18
    assert all(any(r["family"] == f and r["confirm"] == ["volume"] for r in rules) for f in cal.PAIRS)


def test_new_diagnostics_change_only_planted_drift():
    for i in range(15, 18):
        frames, truth = cal.market(i)
        direct, initial = cal.panels.generate("both", 3301000+i, "development")
        at = np.flatnonzero(np.any(truth.direction != initial.direction, axis=1))[0]
        assert np.array_equal(frames[60]["close"][:at+2], direct[60]["close"][:at+2])
        assert not np.array_equal(frames[60]["close"][at+2], direct[60]["close"][at+2])
        assert truth.rule is None
        assert np.allclose(frames[60]["buy"]/frames[60]["volume"],
                           direct[60]["buy"]/direct[60]["volume"])
