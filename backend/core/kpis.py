"""Headline indicators for the dashboard.

Inflation is measured the way the HCP reports it: year-over-year change of the
index (same month one year earlier). Changes in inflation are in percentage
points (pp), not in percent of percent.
"""
import pandas as pd

from core import data
from core.constants import COICOP_SHORT, COICOP_TO_LIBELLE, NATIONAL


def _ranking(latest_yoy: pd.Series, cumulative: pd.Series, names=None, n=5):
    top = latest_yoy.sort_values(ascending=False).head(n)
    return [
        {
            "key": k,
            "name": names.get(k, k) if names else k,
            "inflation": round(float(v), 2),
            "cumulative": round(float(cumulative[k]), 2),
        }
        for k, v in top.items()
    ]


def kpis() -> dict:
    s = data.national_series()
    infl = data.yoy(s)
    last = s.index[-1]
    year_ago = last - pd.DateOffset(years=1)

    full_years = s.groupby(s.index.year).filter(lambda g: len(g) == 12)
    annual = full_years.groupby(full_years.index.year).mean()
    last_year = int(annual.index[-1])
    annual_infl = (annual / annual.shift(1) - 1) * 100

    since_2017 = infl["2018":]
    peak_date = since_2017.idxmax()

    cities = data.city_general().drop(columns=[NATIONAL])
    cats = data.national_categories()
    city_infl, cat_infl = data.yoy(cities).iloc[-1], data.yoy(cats).iloc[-1]
    # base 2017 = 100, so index - 100 is the cumulative change since 2017 in %
    city_cum, cat_cum = cities.iloc[-1] - 100, cats.iloc[-1] - 100

    return {
        "latest_date": last.strftime("%Y-%m-%d"),
        "latest_index": round(float(s.iloc[-1]), 1),
        "inflation_yoy": round(float(infl.iloc[-1]), 2),
        "inflation_yoy_year_ago": round(float(infl.loc[year_ago]), 2),
        "inflation_change_pp": round(float(infl.iloc[-1] - infl.loc[year_ago]), 2) + 0.0,  # avoid -0.0
        "monthly_change": round(float((s.iloc[-1] / s.iloc[-2] - 1) * 100), 2),
        "annual_inflation": {
            "year": last_year,
            "value": round(float(annual_infl.loc[last_year]), 2),
            "previous": round(float(annual_infl.loc[last_year - 1]), 2),
        },
        "mean_inflation_since_2018": round(float(since_2017.mean()), 2),
        "peak_inflation": {
            "date": peak_date.strftime("%Y-%m-%d"),
            "value": round(float(since_2017.max()), 2),
        },
        "cumulative_since_2017": round(float(s.iloc[-1] - 100), 2),
        "top_cities": _ranking(city_infl, city_cum),
        "top_categories": _ranking(cat_infl, cat_cum, names=COICOP_SHORT),
        "category_labels": COICOP_TO_LIBELLE,
    }


def series_payload(wide: pd.DataFrame, names=None) -> dict:
    return {
        "dates": data.date_str(wide.index),
        "series": [
            {"key": c, "name": names.get(c, c) if names else c,
             "values": [None if pd.isna(v) else round(float(v), 3) for v in wide[c]]}
            for c in wide.columns
        ],
    }


def city_series():
    wide = data.city_general()
    cols = [NATIONAL] + [c for c in wide.columns if c != NATIONAL]
    return series_payload(wide[cols])


def category_series():
    return series_payload(data.national_categories(), names=COICOP_SHORT)


def national_inflation():
    s = data.national_series()
    infl = data.yoy(s).dropna()
    return {
        "dates": data.date_str(infl.index),
        "inflation": [round(float(v), 3) for v in infl],
        "index_dates": data.date_str(s.index),
        "index": [round(float(v), 3) for v in s],
        "rebased_until": "2016-12-01",
    }
