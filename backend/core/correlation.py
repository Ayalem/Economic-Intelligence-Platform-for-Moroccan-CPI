"""Correlation analysis between COICOP divisions.

Price indices are trending (non-stationary) series: correlating their levels
gives values close to 1 for almost any pair (spurious correlation). The
analysis therefore uses stationary transforms: year-over-year inflation for
the overview matrix, and month-over-month log changes for the lead/lag
analysis (cross-correlation and Granger causality).
"""
import warnings
from functools import lru_cache

import numpy as np

from core import data
from core.constants import COICOP_SHORT, COICOP_TO_LIBELLE

TRANSFORMS = {
    "yoy": "Inflation sur 12 mois",
    "mom": "Variation mensuelle (log)",
    "level": "Niveaux de l'indice (trompeur)",
}


def _transformed(transform):
    cats = data.national_categories()
    if transform == "yoy":
        return data.yoy(cats).dropna()
    if transform == "mom":
        return data.mom_log_diff(cats).dropna()
    if transform == "level":
        return cats
    raise ValueError(f"transform inconnue : {transform}")


@lru_cache(maxsize=8)
def matrix(transform="yoy"):
    df = _transformed(transform)
    corr = df.corr()
    codes = list(corr.columns)
    return {
        "transform": transform,
        "transform_label": TRANSFORMS[transform],
        "codes": codes,
        "labels": [COICOP_SHORT[c] for c in codes],
        "full_labels": [COICOP_TO_LIBELLE[c] for c in codes],
        "matrix": np.round(corr.to_numpy(), 3).tolist(),
        "n_obs": int(len(df)),
        "start": data.date_str(df.index[:1])[0],
    }


def adf_pvalue(x):
    from statsmodels.tsa.stattools import adfuller
    return float(adfuller(x, autolag="AIC", result_object=False)[1])


@lru_cache(maxsize=256)
def pair(a, b, max_lag=12, granger_lags=6):
    """Lead/lag analysis between divisions a and b (COICOP codes)."""
    from statsmodels.tsa.stattools import grangercausalitytests

    df = data.mom_log_diff(data.national_categories()[[a, b]]).dropna()
    x, y = df[a], df[b]
    n = len(df)

    # ccf[k] = corr(x_t, y_{t+k}): k > 0 means a moves before b
    lags = list(range(-max_lag, max_lag + 1))
    ccf = [float(x.corr(y.shift(-k))) for k in lags]

    def granger(cause, effect):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            res = grangercausalitytests(df[[effect, cause]], maxlag=granger_lags)
        return [{"lag": lag, "p": float(res[lag][0]["ssr_ftest"][1])} for lag in range(1, granger_lags + 1)]

    return {
        "a": {"code": a, "label": COICOP_SHORT[a], "adf_p": adf_pvalue(x)},
        "b": {"code": b, "label": COICOP_SHORT[b], "adf_p": adf_pvalue(y)},
        "n_obs": n,
        "contemporaneous": float(x.corr(y)),
        "ccf": {"lags": lags, "values": ccf, "band": 1.96 / np.sqrt(n)},
        "granger": {"a_to_b": granger(a, b), "b_to_a": granger(b, a)},
        "transform_label": TRANSFORMS["mom"],
    }
