"""Forecast accuracy metrics."""
import numpy as np

import config


def mae(err):
    return float(np.mean(np.abs(err)))


def rmse(err):
    return float(np.sqrt(np.mean(np.square(err))))


def mape(actual, pred):
    actual, pred = np.asarray(actual, float), np.asarray(pred, float)
    return float(np.mean(np.abs((actual - pred) / actual)) * 100)


def mase_scale(train, m=config.SEASONAL_PERIOD):
    """In-sample MAE of the seasonal-naive forecast (Hyndman & Koehler, 2006)."""
    train = np.asarray(train, float)
    return float(np.mean(np.abs(train[m:] - train[:-m])))


def mase(err, scale):
    """Mean absolute scaled error. `scale` may be a scalar or one value per error."""
    return float(np.mean(np.abs(err) / np.asarray(scale, float)))


def coverage(actual, lower, upper):
    """Share (%) of actual values inside the prediction interval."""
    actual = np.asarray(actual, float)
    return float(np.mean((actual >= lower) & (actual <= upper)) * 100)


def mean_width(lower, upper):
    return float(np.mean(np.asarray(upper, float) - np.asarray(lower, float)))
