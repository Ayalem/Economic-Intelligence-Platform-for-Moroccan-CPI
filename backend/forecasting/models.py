"""Forecasting models behind one common interface.

Every model implements:
    fit(y: pd.Series) -> self          y is a monthly series (freq MS)
    predict(h: int) -> Forecast         point forecast + prediction intervals

so the backtest treats them all the same way. Prediction intervals are
returned for every model (not only Prophet) so their calibration can be
evaluated too.
"""
import itertools
import logging
import os
import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import norm

import config

M = config.SEASONAL_PERIOD


@dataclass
class Forecast:
    mean: np.ndarray
    lower: dict  # level -> array
    upper: dict  # level -> array


def _z(level):
    return norm.ppf(0.5 + level / 200)


def _gaussian_forecast(mean, sd, levels):
    mean = np.asarray(mean, dtype=float)
    sd = np.asarray(sd, dtype=float)
    return Forecast(
        mean=mean,
        lower={lv: mean - _z(lv) * sd for lv in levels},
        upper={lv: mean + _z(lv) * sd for lv in levels},
    )


class BaseForecaster:
    key = ""
    label = ""
    family = ""

    def __init__(self, levels=None):
        self.levels = levels or config.INTERVAL_LEVELS

    def fit(self, y: pd.Series):
        raise NotImplementedError

    def predict(self, h: int) -> Forecast:
        raise NotImplementedError

    def describe(self) -> dict:
        return {"key": self.key, "label": self.label, "family": self.family}


# --------------------------------------------------------------------------
# Baselines
# --------------------------------------------------------------------------
class Naive(BaseForecaster):
    """Random walk: every future value equals the last observation."""
    key, label, family = "naive", "Naïf", "Référence"

    def fit(self, y):
        self.last = float(y.iloc[-1])
        self.sigma = float(y.diff().dropna().std(ddof=1))
        return self

    def predict(self, h):
        steps = np.arange(1, h + 1)
        return _gaussian_forecast(np.full(h, self.last), self.sigma * np.sqrt(steps), self.levels)


class SeasonalNaive(BaseForecaster):
    """Every future value equals the value of the same month one year earlier."""
    key, label, family = "snaive", "Naïf saisonnier", "Référence"

    def fit(self, y):
        self.last_season = y.iloc[-M:].to_numpy(dtype=float)
        self.sigma = float((y - y.shift(M)).dropna().std(ddof=1))
        return self

    def predict(self, h):
        steps = np.arange(h)
        mean = self.last_season[steps % M]
        sd = self.sigma * np.sqrt(steps // M + 1)
        return _gaussian_forecast(mean, sd, self.levels)


# --------------------------------------------------------------------------
# Statistical models
# --------------------------------------------------------------------------
def select_sarima_order(y, p_max=2, q_max=2, P_max=1, Q_max=1, d=1, D=1):
    """Pick the SARIMA order with the lowest AIC (to call on training data only)."""
    from statsmodels.tsa.statespace.sarimax import SARIMAX

    results = []
    for p, q, P, Q in itertools.product(range(p_max + 1), range(q_max + 1),
                                        range(P_max + 1), range(Q_max + 1)):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                fit = SARIMAX(y, order=(p, d, q), seasonal_order=(P, D, Q, M)).fit(disp=False)
            except Exception:
                continue
        results.append({"order": [p, d, q], "seasonal_order": [P, D, Q, M], "aic": float(fit.aic)})
    results.sort(key=lambda r: r["aic"])
    return results


class SARIMA(BaseForecaster):
    key, label, family = "sarima", "SARIMA", "Statistique"

    def __init__(self, order=(1, 1, 0), seasonal_order=(1, 1, 1, M), levels=None):
        super().__init__(levels)
        self.order = tuple(order)
        self.seasonal_order = tuple(seasonal_order)

    def fit(self, y):
        from statsmodels.tsa.statespace.sarimax import SARIMAX

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            self.result = SARIMAX(y, order=self.order, seasonal_order=self.seasonal_order).fit(disp=False)
        return self

    def predict(self, h):
        pred = self.result.get_forecast(steps=h)
        mean = pred.predicted_mean.to_numpy()
        lower, upper = {}, {}
        for lv in self.levels:
            ci = pred.conf_int(alpha=1 - lv / 100).to_numpy()
            lower[lv], upper[lv] = ci[:, 0], ci[:, 1]
        return Forecast(mean, lower, upper)

    def describe(self):
        d = super().describe()
        d["spec"] = f"SARIMA{self.order}x{self.seasonal_order}"
        return d


class HoltWinters(BaseForecaster):
    """Additive Holt-Winters (ETS(A,Ad,A)) with damped trend.

    Uses the state-space ETS formulation so that prediction intervals are
    available.
    """
    key, label, family = "hw", "Holt-Winters", "Statistique"

    def fit(self, y):
        from statsmodels.tsa.exponential_smoothing.ets import ETSModel

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            self.model = ETSModel(y, error="add", trend="add", damped_trend=True,
                                  seasonal="add", seasonal_periods=M)
            self.result = self.model.fit(disp=False, maxiter=2000)
        self.n = len(y)
        return self

    def predict(self, h):
        pred = self.result.get_prediction(start=self.n, end=self.n + h - 1)
        mean = np.asarray(pred.predicted_mean)
        lower, upper = {}, {}
        for lv in self.levels:
            frame = pred.summary_frame(alpha=1 - lv / 100)
            lower[lv] = frame["pi_lower"].to_numpy()
            upper[lv] = frame["pi_upper"].to_numpy()
        return Forecast(mean, lower, upper)

    def describe(self):
        d = super().describe()
        d["spec"] = "ETS(A,Ad,A), m=12"
        return d


class ProphetModel(BaseForecaster):
    key, label, family = "prophet", "Prophet", "Statistique"

    def __init__(self, levels=None, n_samples=1000, seed=config.RANDOM_SEED):
        super().__init__(levels)
        self.n_samples = n_samples
        self.seed = seed

    def fit(self, y):
        from prophet import Prophet

        logging.getLogger("cmdstanpy").setLevel(logging.WARNING)
        logging.getLogger("prophet").setLevel(logging.WARNING)
        self.model = Prophet(
            yearly_seasonality=True, weekly_seasonality=False, daily_seasonality=False,
            changepoint_prior_scale=0.1, changepoint_range=0.95,
            uncertainty_samples=self.n_samples,
        )
        self.model.fit(pd.DataFrame({"ds": y.index, "y": y.to_numpy()}))
        return self

    def predict(self, h):
        future = self.model.make_future_dataframe(periods=h, freq="MS", include_history=False)
        mean = self.model.predict(future)["yhat"].to_numpy()
        np.random.seed(self.seed)
        samples = self.model.predictive_samples(future)["yhat"]  # shape (h, n_samples)
        lower = {lv: np.percentile(samples, 50 - lv / 2, axis=1) for lv in self.levels}
        upper = {lv: np.percentile(samples, 50 + lv / 2, axis=1) for lv in self.levels}
        return Forecast(mean, lower, upper)

    def describe(self):
        d = super().describe()
        d["spec"] = "Prophet (saisonnalité annuelle, changepoint_prior_scale=0.1)"
        return d


# --------------------------------------------------------------------------
# Deep learning
# --------------------------------------------------------------------------
class LSTMModel(BaseForecaster):
    """Small LSTM on month-over-month log changes, forecasting recursively.

    Modelling changes instead of levels lets the network forecast index values
    above anything it saw in training (a level LSTM cannot extrapolate a
    trending CPI). Several seeds are trained and averaged to reduce the
    run-to-run variance of neural networks. Intervals are Gaussian
    approximations based on the in-sample one-step residuals.
    """
    key, label, family = "lstm", "LSTM", "Deep learning"

    def __init__(self, window=12, units=32, epochs=300, n_seeds=3,
                 seed=config.RANDOM_SEED, levels=None):
        super().__init__(levels)
        self.window = window
        self.units = units
        self.epochs = epochs
        self.n_seeds = n_seeds
        self.seed = seed

    def _windows(self, z):
        X = np.stack([z[i:i + self.window] for i in range(len(z) - self.window)])
        return X[..., None], z[self.window:]

    def fit(self, y):
        os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
        import tensorflow as tf

        r = (np.log(y.to_numpy(dtype=float)[1:]) - np.log(y.to_numpy(dtype=float)[:-1])) * 100
        self.mu, self.sd = r.mean(), r.std()
        z = (r - self.mu) / self.sd
        X, t = self._windows(z)

        self.nets = []
        for k in range(self.n_seeds):
            tf.keras.utils.set_random_seed(self.seed + k)
            net = tf.keras.Sequential([
                tf.keras.layers.Input(shape=(self.window, 1)),
                tf.keras.layers.LSTM(self.units),
                tf.keras.layers.Dense(1),
            ])
            net.compile(optimizer=tf.keras.optimizers.Adam(1e-3), loss="mse")
            stop = tf.keras.callbacks.EarlyStopping(patience=25, restore_best_weights=True)
            # validation_split takes the most recent 15% (no shuffling across time)
            net.fit(X, t, epochs=self.epochs, batch_size=16, validation_split=0.15,
                    shuffle=True, callbacks=[stop], verbose=0)
            self.nets.append(net)

        fitted = self._ensemble(X)
        self.sigma = float(np.std((t - fitted) * self.sd, ddof=1))  # in % log points
        self.z_last = z[-self.window:]
        self.last_level = float(y.iloc[-1])
        return self

    def _ensemble(self, X):
        return np.mean([net(X, training=False).numpy().ravel() for net in self.nets], axis=0)

    def predict(self, h):
        window = list(self.z_last)
        steps = []
        for _ in range(h):
            x = np.array(window[-self.window:])[None, :, None]
            nxt = float(self._ensemble(x)[0])
            steps.append(nxt)
            window.append(nxt)
        r = np.array(steps) * self.sd + self.mu         # predicted log changes in %
        cum = np.cumsum(r) / 100
        mean = self.last_level * np.exp(cum)
        spread = self.sigma / 100 * np.sqrt(np.arange(1, h + 1))
        lower = {lv: self.last_level * np.exp(cum - _z(lv) * spread) for lv in self.levels}
        upper = {lv: self.last_level * np.exp(cum + _z(lv) * spread) for lv in self.levels}
        return Forecast(mean, lower, upper)

    def describe(self):
        d = super().describe()
        d["spec"] = (f"LSTM({self.units}) sur variations log mensuelles, fenêtre {self.window}, "
                     f"moyenne de {self.n_seeds} graines")
        return d


MODEL_ORDER = ["naive", "snaive", "sarima", "hw", "prophet", "lstm"]


def make_factories(sarima_order=None, sarima_seasonal=None, lstm_seeds=3):
    """Return {key: zero-arg factory} so each backtest origin gets a fresh model."""
    sarima_kwargs = {}
    if sarima_order is not None:
        sarima_kwargs = {"order": sarima_order, "seasonal_order": sarima_seasonal}
    return {
        "naive": lambda: Naive(),
        "snaive": lambda: SeasonalNaive(),
        "sarima": lambda: SARIMA(**sarima_kwargs),
        "hw": lambda: HoltWinters(),
        "prophet": lambda: ProphetModel(),
        "lstm": lambda: LSTMModel(n_seeds=lstm_seeds),
    }
