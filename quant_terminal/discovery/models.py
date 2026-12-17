"""Grilla exhaustiva limitada. Ningún parámetro depende del rendimiento exterior."""
from itertools import product
import warnings

import numpy as np

from .config import GROUPS, experiment
from .data import DELAY, WARM, keys, labels

MODEL_SEED = 2701


def grid(config):
    c = experiment(config)
    rules = []
    for strict, level, group, model in product((0, 1), (0, 1), c["features"], c["models"]):
        columns = GROUPS[group]
        params, size = {
            "logit": (dict(C=(.05, .5)[level], max_iter=200, solver="lbfgs", random_state=MODEL_SEED), 1),
            "boost": (dict(n_estimators=(12, 24)[level], max_depth=2, learning_rate=.1,
                           min_samples_leaf=24, random_state=MODEL_SEED), (36, 72)[level]),
            "tree": (dict(max_depth=level+1, min_samples_leaf=24, random_state=MODEL_SEED), (1, 3)[level]),
            "ridge": (dict(alpha=(1., 10.)[level], solver="cholesky"), 1),
        }[model]
        thresholds = (45, 80) if model == "ridge" else (.54, .60)
        rules.append(dict(number=len(rules)+1, model=model, group=group, columns=columns.copy(),
                          params=params, complexity=len(columns)+size, threshold=thresholds[strict],
                          min_rms=20*strict, family="ASD-01" if c["source"] == "asd" else "synthetic",
                          parent=f"{model}/{group}"))
    return rules[:c["trials"]]


def fit(panel, rule, start, stop):
    from sklearn.ensemble import GradientBoostingClassifier, GradientBoostingRegressor
    from sklearn.exceptions import ConvergenceWarning
    from sklearn.linear_model import LogisticRegression, Ridge
    from sklearn.preprocessing import StandardScaler
    from sklearn.tree import DecisionTreeClassifier

    span = DELAY + panel.config["horizon"]
    names = rule["columns"]
    futures = rule["family"] == "ASD-02"
    if futures:
        from .futures.contract import COLUMNS
        columns = COLUMNS
    else:
        columns = keys(panel.config)
    indices = [columns.index(k) for k in names]
    x = panel.x[:, :, indices]
    train = x[WARM:start-span].reshape(-1, len(names))
    test = x[start:stop-span].reshape(-1, len(names))
    y = labels(panel, WARM, start).ravel()
    if len(np.unique(y)) < 2 or not len(test):
        raise ValueError("Datos insuficientes para el ajuste.")
    scaler = StandardScaler()
    model = {"logit": LogisticRegression, "boost": GradientBoostingClassifier, "boost_return": GradientBoostingRegressor,
             "tree": DecisionTreeClassifier, "ridge": Ridge}[rule["model"]](**rule["params"])
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        model.fit(scaler.fit_transform(train), y)
    transformed = scaler.transform(test)
    pred = (model.predict(transformed) if rule["model"] in ("ridge", "boost_return")
            else model.predict_proba(transformed)[:, 1])
    if futures:
        pred = pred.round(8)
    if not np.isfinite(pred).all():
        raise ValueError("Predicciones no finitas.")
    info = dict(mean=scaler.mean_.tolist(), scale=scaler.scale_.tolist(), samples=len(train),
                baseline=float(y.mean()), first=panel.clock[0], last=panel.clock[start-span-1-WARM])
    if hasattr(model, "coef_"):
        coefficients = model.coef_.ravel()
        info.update(weights=coefficients.tolist(), intercept=float(np.ravel(model.intercept_)[0]))
        importance = abs(coefficients)
    else:
        importance = model.feature_importances_
    info["importance"] = dict(zip(names, (importance / (importance.sum() or 1)).tolist(), strict=True))
    return pred.reshape(-1, len(panel.markets)), info


def predictive(panel, pred, info, start, stop):
    y = labels(panel, start, stop)
    regression = panel.config["target"] == "return"
    threshold = 0 if regression else .5
    recent = panel.x[start:start+len(y), :, 0]
    simple = recent if regression else np.where(recent > 0, .55, .45)

    def error(values):
        return float(np.mean((values-y)**2))

    return dict(metric="MSE" if regression else "Brier", error=error(pred), constant=error(threshold),
                reference=error(simple), training=error(info["baseline"]), observations=int(y.size),
                accuracy=float(np.mean((pred > threshold) == (y > threshold))))
