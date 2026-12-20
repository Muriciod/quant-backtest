"""Comparación técnica opcional de Windows, sin archivos de mercado ni dependencias del producto."""
from hashlib import sha256
import json
import os
from statistics import median
import sys
from time import perf_counter


def probe():
    for key in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","NUMEXPR_NUM_THREADS"):
        os.environ[key] = "1"
    import numpy as np
    import lightgbm as lgb
    import sklearn
    import xgboost as xgb
    from sklearn.ensemble import HistGradientBoostingRegressor
    from threadpoolctl import threadpool_limits

    rng = np.random.default_rng(28999)
    x,y,test = rng.standard_normal((73000,10)),rng.standard_normal(73000),rng.standard_normal((10800,10))
    common = dict(max_depth=2,learning_rate=.1,random_state=2903)
    trees = dict(**common,n_estimators=20,n_jobs=1,max_bin=63)
    methods = [
        ("sklearn",sklearn.__version__,lambda: HistGradientBoostingRegressor(
            **common,max_iter=20,max_bins=63,early_stopping=False,min_samples_leaf=32)),
        ("lightgbm",lgb.__version__,lambda: lgb.LGBMRegressor(
            **trees,min_child_samples=32,num_leaves=4,deterministic=True,force_col_wise=True,verbosity=-1)),
        ("xgboost",xgb.__version__,lambda: xgb.XGBRegressor(
            **trees,min_child_weight=32,tree_method="hist",device="cpu"))]
    output = dict(frozen=bool(getattr(sys,"frozen",False)))
    with threadpool_limits(limits=1):
        for name,version,make in methods:
            elapsed,results = [],set()
            for _ in range(3):
                start = perf_counter()
                model = make().fit(x,y)
                pred = model.booster_.predict(test,num_threads=1) if name=="lightgbm" else model.predict(test)
                elapsed.append(perf_counter()-start)
                assert pred.shape==(10800,) and np.all(np.isfinite(pred))
                results.add(sha256(pred.tobytes()).hexdigest())
            assert len(results)==1,(name,results)
            output[name] = dict(version=version,sha256=results.pop(),median_s=median(elapsed),runs_s=elapsed)
    print(json.dumps(output,sort_keys=True),flush=True)


if __name__=="__main__":
    probe()
