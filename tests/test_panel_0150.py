from research.panel_0150 import label


def test_no_outcome_assigned_to_rejected_case():
    r=dict(near=True,extreme=True,confirmed=False)
    assert label(r,None)=="Sin confirmación"
    assert label(r|dict(near=False),None)=="Sin proximidad"
    assert label(r|dict(extreme=False),None)=="Sin desequilibrio"
    assert label(r|dict(confirmed=True),None)=="Sin valoración"
    assert label(r|dict(confirmed=True),dict(example="ambiguo"))=="Ambiguo"


def test_censored_signal_preserves_timing_but_has_no_pnl():
    from research.panel_0150 import case_data
    r=dict(near=True,extreme=True,confirmed=True)
    data=case_data(r,dict(status="missing"))
    assert data["signal"] and data["result"] is None
    assert data["label"]=="Sin valoración"
