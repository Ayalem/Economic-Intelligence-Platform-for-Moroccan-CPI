"""Rolling-origin (expanding window) backtest.

For each origin t (the last month of training data) the model is refit on
y[:t] and forecasts 1..H months ahead. Every model is evaluated on exactly
the same origins and targets, so the comparison is like-for-like and the
Diebold-Mariano test can pair the errors.
"""
import time

import numpy as np
import pandas as pd

import config
from evaluation import metrics
from evaluation.stats import diebold_mariano


def origins_for(y, n_origins=config.N_ORIGINS):
    """The last n_origins months before the final observation."""
    return list(y.index[-(n_origins + 1):-1])


def run_model(y, factory, origins, max_h=config.MAX_HORIZON, levels=config.INTERVAL_LEVELS,
              log=print, key=""):
    rows = []
    start = time.time()
    for i, origin in enumerate(origins):
        train = y[:origin]
        future = y[y.index > origin]
        h = min(max_h, len(future))
        fc = factory().fit(train).predict(h)
        scale = metrics.mase_scale(train)
        for step in range(h):
            row = {
                "origin": origin, "h": step + 1, "target": future.index[step],
                "actual": float(future.iloc[step]), "mean": float(fc.mean[step]), "scale": scale,
            }
            for lv in levels:
                row[f"lo{lv}"] = float(fc.lower[lv][step])
                row[f"hi{lv}"] = float(fc.upper[lv][step])
            rows.append(row)
        if (i + 1) % 12 == 0 or i + 1 == len(origins):
            log(f"  [{key}] {i + 1}/{len(origins)} origines ({time.time() - start:.0f}s)")
    df = pd.DataFrame(rows)
    df["error"] = df["actual"] - df["mean"]
    return df


def metrics_by_horizon(df, levels=config.INTERVAL_LEVELS):
    """Accuracy and calibration for one model, one row per horizon."""
    out = []
    for h, g in df.groupby("h"):
        row = {
            "h": int(h), "n": int(len(g)),
            "MAE": metrics.mae(g["error"]),
            "RMSE": metrics.rmse(g["error"]),
            "MAPE": metrics.mape(g["actual"], g["mean"]),
            "MASE": metrics.mase(g["error"], g["scale"]),
            "bias": float(g["error"].mean()),
        }
        for lv in levels:
            row[f"coverage{lv}"] = metrics.coverage(g["actual"], g[f"lo{lv}"], g[f"hi{lv}"])
            row[f"width{lv}"] = metrics.mean_width(g[f"lo{lv}"], g[f"hi{lv}"])
        out.append(row)
    return out


def paired_errors(raw, a, b, h):
    """Errors of models a and b at horizon h, aligned on the same targets."""
    ea = raw[a][raw[a]["h"] == h].set_index("origin")["error"]
    eb = raw[b][raw[b]["h"] == h].set_index("origin")["error"]
    common = ea.index.intersection(eb.index)
    return ea.loc[common].to_numpy(), eb.loc[common].to_numpy()


def dm_matrix(raw, models, h):
    """Pairwise DM tests at horizon h: matrix[i][j] compares model i with model j."""
    matrix = []
    for a in models:
        row = []
        for b in models:
            if a == b:
                row.append(None)
                continue
            e1, e2 = paired_errors(raw, a, b, h)
            stat, p = diebold_mariano(e1, e2, h=h)
            row.append({"stat": None if np.isnan(stat) else stat, "p": None if np.isnan(p) else p})
        matrix.append(row)
    return matrix
