import numpy as np
import pandas as pd
import pytest

from core import data
from core.constants import COICOP_TO_LIBELLE, NATIONAL


def test_national_series_is_complete_monthly():
    s = data.national_series()
    assert s.index[0] == pd.Timestamp("2007-01-01")
    assert s.index.freqstr == "MS"
    assert s.isna().sum() == 0
    expected = pd.date_range(s.index[0], s.index[-1], freq="MS")
    assert s.index.equals(expected)


def test_base_2017_averages_100():
    s = data.national_series()
    assert abs(s.loc["2017"].mean() - 100) < 0.05


def test_chaining_has_no_jump_at_the_link():
    """The month-over-month change across Dec 2016 -> Jan 2017 must be ordinary."""
    s = data.national_series()
    mom = s.pct_change().dropna() * 100
    link = mom.loc["2017-01-01"]
    assert abs(link) < 4 * mom.std()


def test_chaining_preserves_old_base_growth():
    old = data._load_2006_national()
    s = data.national_series()
    span = slice("2008-01-01", "2016-12-01")
    np.testing.assert_allclose(old[span].pct_change().dropna(), s[span].pct_change().dropna(), atol=1e-12)


def test_category_and_city_tables():
    cats = data.national_categories()
    assert list(cats.columns) == sorted(COICOP_TO_LIBELLE)
    cities = data.city_general()
    assert NATIONAL in cities.columns and len(cities.columns) == 19
    assert cats.isna().sum().sum() == 0


def test_yoy():
    s = pd.Series([100.0] * 12 + [110.0], index=pd.date_range("2020-01-01", periods=13, freq="MS"))
    assert data.yoy(s).iloc[-1] == pytest.approx(10.0)

