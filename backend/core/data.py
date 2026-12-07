"""Data loading and preparation.

Every loader is cached: the Excel files are read once per process instead of
on every API request. Loaders return copies so callers can't corrupt the cache.
"""
from functools import lru_cache

import numpy as np
import pandas as pd

import config
from core.constants import CITY_MAP, COICOP_TO_LIBELLE, FRENCH_MONTHS, GENERAL, NATIONAL


@lru_cache(maxsize=1)
def _load_long() -> pd.DataFrame:
    """Base-2017 file in long format: VILLE, coicop, libelle, Date, IPC."""
    raw = pd.read_excel(config.IPC_2017_PATH, dtype={"coicop": str})
    date_cols = [c for c in raw.columns if isinstance(c, pd.Timestamp) or hasattr(c, "year")]
    df = raw.melt(
        id_vars=["VILLE", "coicop", "libelle"],
        value_vars=date_cols,
        var_name="Date",
        value_name="IPC",
    )
    df["VILLE"] = df["VILLE"].map(CITY_MAP)
    df["coicop"] = df["coicop"].fillna("").str.strip()
    df["libelle"] = df["libelle"].astype(str).str.strip()
    df["Date"] = pd.to_datetime(df["Date"])
    df["IPC"] = pd.to_numeric(df["IPC"], errors="coerce")
    return df


def load_long() -> pd.DataFrame:
    return _load_long().copy()


@lru_cache(maxsize=1)
def _city_general() -> pd.DataFrame:
    df = _load_long()
    df = df[df["libelle"] == GENERAL]
    wide = df.pivot_table(index="Date", columns="VILLE", values="IPC")
    wide.index = pd.DatetimeIndex(wide.index, freq="MS")
    return wide


def city_general() -> pd.DataFrame:
    """General index per city (Date x city, includes 'National')."""
    return _city_general().copy()


@lru_cache(maxsize=1)
def _national_categories() -> pd.DataFrame:
    df = _load_long()
    df = df[(df["VILLE"] == NATIONAL) & (df["coicop"].isin(COICOP_TO_LIBELLE))]
    wide = df.pivot_table(index="Date", columns="coicop", values="IPC")
    wide = wide[sorted(wide.columns)]
    wide.index = pd.DatetimeIndex(wide.index, freq="MS")
    return wide


def national_categories() -> pd.DataFrame:
    """National index per COICOP division (Date x code '01'..'12')."""
    return _national_categories().copy()


@lru_cache(maxsize=1)
def _load_2006_national() -> pd.Series:
    """National general index in the former base (2006=100), 2007-2017."""
    sheets = pd.read_excel(config.IPC_2006_PATH, sheet_name=None)
    values = {}
    for name, sheet in sheets.items():
        year = int("".join(ch for ch in name if ch.isdigit()))
        sheet.columns = [str(c).strip() for c in sheet.columns]
        row = sheet[sheet["LIBELLE"].astype(str).str.strip() == GENERAL].iloc[0]
        for month_name, month in FRENCH_MONTHS.items():
            values[pd.Timestamp(year=year, month=month, day=1)] = float(row[month_name])
    s = pd.Series(values).sort_index()
    s.index = pd.DatetimeIndex(s.index, freq="MS")
    return s


def chain_factor() -> float:
    """Link coefficient between base 2006 and base 2017.

    Base 2017=100 means the 2017 annual average equals 100. Both files cover
    the whole of 2017, so the factor is the ratio of the 2017 annual averages
    (annual-overlap chaining, the convention used for CPI rebasing).
    """
    old = _load_2006_national()
    new = _city_general()[NATIONAL]
    return new.loc["2017"].mean() / old.loc["2017"].mean()


@lru_cache(maxsize=1)
def _national_series() -> pd.Series:
    old = _load_2006_national() * chain_factor()
    new = _city_general()[NATIONAL]
    s = pd.concat([old[old.index < new.index[0]], new])
    s.index = pd.DatetimeIndex(s.index, freq="MS")
    s.name = "IPC"
    return s


def national_series() -> pd.Series:
    """National general CPI, base 2017=100, monthly from 2007-01 (chained)."""
    return _national_series().copy()


def yoy(df):
    """Year-over-year inflation in % (works on a Series or a DataFrame)."""
    return (df / df.shift(12) - 1) * 100


def mom_log_diff(df):
    """Month-over-month log change in % (a stationary transform of the index)."""
    return np.log(df).diff() * 100


def date_str(index) -> list:
    return [d.strftime("%Y-%m-%d") for d in index]
