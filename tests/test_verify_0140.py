import pandas as pd
import pytest
from research.verify_0140 import check_levels


def test_equal_total_with_wrong_side_does_not_reconcile():
    f=pd.DataFrame(dict(buy=[3.],sell=[2.],delta=[1.],volume=[5.],quote=[50.],poc=[10.]))
    x=pd.DataFrame(dict(minute=[0],price=[10.],buy=[3.],sell=[2.],delta=[1.],poc=[True],share=[1.]))
    check_levels(x,f)
    with pytest.raises(ValueError):
        check_levels(x.assign(sell=3.,buy=2.,delta=-1.),f)
