"""External drivers of Moroccan consumer prices.

    python -m research.external      # (re)download into data/external/

Sources (all public, monthly):
- Brent crude, USD/barrel ............ IMF Primary Commodity Prices via FRED (POILBREUSDM)
- Global food price index ............ IMF Primary Commodity Prices via FRED (PFOODINDEXM)
- Natural gas, Europe, USD/MMBtu ..... IMF Primary Commodity Prices via FRED (PNGASEUUSDM)
- USD/MAD and EUR/MAD ................ Yahoo Finance (MAD=X, EURMAD=X), monthly close
- Bank Al-Maghrib policy rate ........ BAM monetary-policy decisions (table below, end of month)

Downloaded files are committed so the analysis runs offline.
"""
import json
import urllib.request
from io import StringIO

import pandas as pd

import config

EXT_DIR = config.DATA_DIR / "external"

FRED = {
    "brent_usd": "POILBREUSDM",
    "world_food_index": "PFOODINDEXM",
    "gas_europe_usd": "PNGASEUUSDM",
}
YAHOO = {"usd_mad": "MAD=X", "eur_mad": "EURMAD=X"}

# Bank Al-Maghrib key rate decisions (date of the board meeting, new rate in %).
# Sources: BAM press releases as reported by TelQuel, Le360, Hespress, FNH.
POLICY_RATE_DECISIONS = [
    ("2016-03-22", 2.25),
    ("2020-03-17", 2.00),
    ("2020-06-16", 1.50),
    ("2022-09-27", 2.00),
    ("2022-12-20", 2.50),
    ("2023-03-21", 3.00),
    ("2024-06-25", 2.75),
    ("2024-12-17", 2.50),
    ("2025-03-18", 2.25),
]


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8")


def download():
    EXT_DIR.mkdir(parents=True, exist_ok=True)
    for name, sid in FRED.items():
        csv = _get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}")
        df = pd.read_csv(StringIO(csv))
        df.columns = ["date", name]
        df.to_csv(EXT_DIR / f"{name}.csv", index=False)
        print(f"{name}: {len(df)} mois, jusqu'à {df['date'].iloc[-1]}")
    for name, ticker in YAHOO.items():
        raw = json.loads(_get(f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?interval=1mo&range=25y"))
        res = raw["chart"]["result"][0]
        # timestamps are local midnight on the 1st; shift by the exchange's UTC offset so that
        # e.g. 1 October 00:00 (UTC+1) is not read as 30 September in UTC
        offset = res["meta"].get("gmtoffset", 0)
        dates = (pd.to_datetime(res["timestamp"], unit="s") + pd.to_timedelta(offset + 43200, unit="s"))
        dates = dates.to_period("M").to_timestamp()
        df = pd.DataFrame({"date": dates.strftime("%Y-%m-%d"), name: res["indicators"]["quote"][0]["close"]})
        df = df.dropna().drop_duplicates("date", keep="last")
        df.to_csv(EXT_DIR / f"{name}.csv", index=False)
        print(f"{name}: {len(df)} mois, jusqu'à {df['date'].iloc[-1]}")


def policy_rate(index):
    """Policy rate in force at the end of each month of `index`."""
    s = pd.Series({pd.Timestamp(d): r for d, r in POLICY_RATE_DECISIONS}).sort_index()
    month_end = index + pd.offsets.MonthEnd(0)
    return pd.Series(s.reindex(s.index.union(month_end)).ffill().reindex(month_end).to_numpy(),
                     index=index, name="policy_rate")


def load(start="2007-01-01", end=None):
    """All external drivers as one monthly DataFrame (index: month start)."""
    frames = []
    for name in list(FRED) + list(YAHOO):
        df = pd.read_csv(EXT_DIR / f"{name}.csv", parse_dates=["date"]).set_index("date")
        frames.append(df[name])
    out = pd.concat(frames, axis=1).loc[start:end]
    out.index = pd.DatetimeIndex(out.index, freq="MS")
    out["brent_mad"] = out["brent_usd"] * out["usd_mad"]
    out["policy_rate"] = policy_rate(out.index)
    return out


if __name__ == "__main__":
    download()
