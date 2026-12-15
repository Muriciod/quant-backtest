import pandas as pd
import pytest
from research import pilot_0140 as pilot


def test_id_gaps_separate_from_duplicate_or_reversal():
    assert pilot.gaps(pd.Series([10,11,14]),8)==3
    for values in ([8,10],[11,11],[11,9]):
        with pytest.raises(ValueError):
            pilot.gaps(pd.Series(values),8)


def test_missing_quotes_not_carried_from_previous_session():
    b=pd.DataFrame({"time":[100,200]})
    q=pd.DataFrame({"time":[100],"spread_bp":[5.],"delay_ms":[3]})
    x=pilot.align_quotes(b,q)
    assert x.iloc[0].post_spread_bp==5 and pd.isna(x.iloc[1].post_spread_bp)


def test_two_interleaved_runs_preserve_id_and_event_order_across_chunks():
    data=pd.DataFrame(dict(update_id=[1,10,2,11,3,12,4],event_time=[10,100,20,101,30,102,40]))
    out=list(pilot.quote_runs([data.iloc[:4],data.iloc[4:]]))
    assert [list(a.update_id) for a in out]==[[1,2],[10,11],[3,4],[12]]
    data.loc[4,"update_id"]=2
    with pytest.raises(ValueError):
        list(pilot.quote_runs([data.iloc[:4],data.iloc[4:]]))


def test_new_output_only(tmp_path):
    with pytest.raises(FileExistsError):
        pilot.run(tmp_path)
