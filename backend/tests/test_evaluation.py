import numpy as np
import pandas as pd
import pytest

from evaluation import backtest, metrics
from evaluation.stats import diebold_mariano
from forecasting.models import Naive, SeasonalNaive


def test_metrics_hand_computed():
    actual = np.array([100.0, 102.0, 104.0])
    pred = np.array([101.0, 100.0, 104.0])
    err = actual - pred
    assert metrics.mae(err) == pytest.approx(1.0)
    assert metrics.rmse(err) == pytest.approx(np.sqrt(5 / 3))
    assert metrics.mape(actual, pred) == pytest.approx((1 / 100 + 2 / 102) / 3 * 100)
    assert metrics.coverage(actual, actual - 1, actual + 1) == 100


def test_mase_scale_is_seasonal_naive_mae():
    train = np.arange(24, dtype=float)  # y_t - y_{t-12} = 12 everywhere
    assert metrics.mase_scale(train, m=12) == 12


def test_diebold_mariano_detects_clear_difference_and_symmetry():
    rng = np.random.default_rng(0)
    good, bad = rng.normal(0, 1, 200), rng.normal(0, 3, 200)
    stat, p = diebold_mariano(good, bad, h=1)
    assert stat < 0 and p < 0.01
    stat2, p2 = diebold_mariano(bad, good, h=1)
    assert stat2 == pytest.approx(-stat) and p2 == pytest.approx(p)


def test_diebold_mariano_identical_errors():
    e = np.ones(10)
    assert np.isnan(diebold_mariano(e, e)[0])


def _toy_series(n=60):
    idx = pd.date_range("2015-01-01", periods=n, freq="MS")
    noise = np.random.default_rng(1).normal(0, 0.1, n)
    return pd.Series(100 + np.arange(n) * 0.2 + np.sin(np.arange(n) * 2 * np.pi / 12) + noise, index=idx)


def test_backtest_never_trains_on_the_future():
    y = _toy_series()
    seen = []

    class Spy(Naive):
        def fit(self, train):
            seen.append(train.index[-1])
            return super().fit(train)

    origins = backtest.origins_for(y, n_origins=6)
    df = backtest.run_model(y, Spy, origins, max_h=3, log=lambda *_: None)
    assert seen == origins
    assert (df["target"] > df["origin"]).all()
    # each target is exactly h months after its origin
    months = (df["target"].dt.year - df["origin"].dt.year) * 12 + df["target"].dt.month - df["origin"].dt.month
    assert (months == df["h"]).all()


def test_seasonal_naive_repeats_last_year():
    y = _toy_series(36)
    fc = SeasonalNaive().fit(y).predict(14)
    np.testing.assert_allclose(fc.mean[:12], y.iloc[-12:].to_numpy())
    np.testing.assert_allclose(fc.mean[12:], y.iloc[-12:-10].to_numpy())
    assert (fc.upper[95] > fc.upper[80]).all()
