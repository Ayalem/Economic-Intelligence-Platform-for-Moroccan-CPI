"""Statistical tests used to compare forecasts."""
import numpy as np
from scipy import stats


def diebold_mariano(e1, e2, h=1, power=2):
    """Diebold-Mariano test with the Harvey, Leybourne & Newbold (1997) correction.

    H0: both forecasts have the same expected loss (|e|^power).
    The statistic is negative when model 1 has the smaller loss.
    h-step forecast errors are autocorrelated up to lag h-1, which the
    long-run variance accounts for.

    Returns (statistic, two-sided p-value) or (nan, nan) when undefined.
    """
    e1, e2 = np.asarray(e1, float), np.asarray(e2, float)
    d = np.abs(e1) ** power - np.abs(e2) ** power
    T = len(d)
    if T < 3 or np.allclose(d, 0):
        return float("nan"), float("nan")
    d_bar = d.mean()
    dc = d - d_bar
    gamma = [np.dot(dc[k:], dc[:T - k]) / T for k in range(h)]
    lrv = gamma[0] + 2 * sum(gamma[1:])
    if lrv <= 0:  # can happen in small samples; fall back to the plain variance
        lrv = gamma[0]
    dm = d_bar / np.sqrt(lrv / T)
    correction = np.sqrt((T + 1 - 2 * h + h * (h - 1) / T) / T)
    stat = float(dm * correction)
    p = float(2 * stats.t.sf(abs(stat), df=T - 1))
    return stat, p


def ljung_box(residuals, lags=(6, 12)):
    from statsmodels.stats.diagnostic import acorr_ljungbox

    res = np.asarray(residuals, float)
    res = res[~np.isnan(res)]
    out = acorr_ljungbox(res, lags=list(lags))
    return {int(lag): float(p) for lag, p in zip(lags, out["lb_pvalue"])}
