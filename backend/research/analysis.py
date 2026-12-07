"""Policy-oriented analysis of Moroccan consumer prices (base 2017, national level).

Every function returns plain pandas/dict results so it can be used both by the
research notebook (notebooks/analyse_energie_inflation.ipynb) and by the
platform (python -m research.build -> artifacts/research.json).

Conventions
- Inflation = year-over-year change of an index, in %.
- Short-run dynamics use month-over-month log changes (x100), seasonally
  adjusted by removing calendar-month means, which makes them stationary.
- Inference uses HAC (Newey-West) standard errors; families of tests are
  corrected with Benjamini-Hochberg (false discovery rate).
"""
from functools import lru_cache

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.optimize import nnls
from scipy.stats import spearmanr
from statsmodels.stats.multitest import multipletests

from core import data
from core.constants import COICOP_SHORT, NATIONAL
from research import external

START, END = "2017-01-01", "2025-05-01"
SHOCK = ("2022-01-01", "2023-12-01")

# Published HCP weights (base 2017, % of the basket) available for cross-checking
PUBLISHED_WEIGHTS = {"01": 37.114, "04": 14.177, "07": 10.513, "06": 8.444,
                     "05": 4.166, "03": 3.582, "08": 3.103}

ITEMS = {
    "0722": "Carburants",
    "0451": "Électricité",
    "0452": "Gaz butane",
    "0454": "Combustibles solides",
    "045": "Énergie du logement",
    "01": "Alimentation",
    "0111": "Pain et céréales",
    "0112": "Viande",
    "0114": "Lait, fromage, œufs",
    "0115": "Huiles et graisses",
    "0116": "Fruits",
    "0117": "Légumes",
    "0118": "Sucre",
    "073": "Services de transport",
    "0732": "Transport routier",
    "07": "Transports",
    "11": "Restaurants et hôtels",
}


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
@lru_cache(maxsize=None)
def _tree():
    df = data.load_long()
    sub = df[df["VILLE"] == NATIONAL]
    wide = sub.pivot_table(index="Date", columns="coicop", values="IPC")
    wide = wide.drop(columns=[c for c in wide.columns if c == ""], errors="ignore")
    wide.index = pd.DatetimeIndex(wide.index, freq="MS")
    labels = sub.drop_duplicates("coicop").set_index("coicop")["libelle"].to_dict()
    return wide, labels


def national_tree():
    """National index for every COICOP code (Date x code) and code -> label."""
    wide, labels = _tree()
    return wide.copy(), dict(labels)


def headline():
    return data.city_general()[NATIONAL]


def label(code):
    return ITEMS.get(code) or COICOP_SHORT.get(code) or _tree()[1].get(code, code)


def sa_log_change(s):
    """Seasonally adjusted month-over-month log change, in %."""
    r = np.log(s).diff() * 100
    return (r - r.groupby(r.index.month).transform("mean")).dropna()


@lru_cache(maxsize=1)
def externals():
    return external.load(START, END)


# ---------------------------------------------------------------------------
# 1. Basket weights and contributions
# ---------------------------------------------------------------------------
def _children(code, columns):
    n = 3 if len(code) == 2 else len(code) + 1
    return [c for c in columns if c.startswith(code) and len(c) == n]


def _fit_weights(parent, children):
    wide, _ = _tree()
    w, _ = nnls(wide[children].to_numpy(), wide[parent].to_numpy())
    fitted = wide[children].to_numpy() @ w
    rmse = float(np.sqrt(np.mean((fitted - wide[parent].to_numpy()) ** 2)))
    return pd.Series(w, index=children), rmse


@lru_cache(maxsize=1)
def basket_weights():
    """Weights (share of the national basket) implied by the index itself.

    A fixed-basket (Laspeyres) index is a weighted sum of its components, so
    non-negative least squares recovers the weights. The general index is
    regressed on the 12 divisions, then each division on its groups, etc.
    Returns {code: weight} for every code reached and a fit-quality table.
    """
    wide, _ = _tree()
    div = sorted(c for c in wide.columns if len(c) == 2)
    w_div, rmse = _fit_weights_general(div)
    weights = {c: float(v) for c, v in (w_div / w_div.sum()).items()}
    quality = [{"parent": "GENERAL", "sum": float(w_div.sum()), "rmse": rmse}]
    for parent in ["01", "011", "04", "045", "07", "072", "073"]:
        kids = _children(parent, wide.columns)
        w, r = _fit_weights(parent, kids)
        quality.append({"parent": parent, "sum": float(w.sum()), "rmse": r})
        for k, v in (w / w.sum()).items():
            weights[k] = weights[parent] * float(v)
    return weights, pd.DataFrame(quality)


def _fit_weights_general(div):
    wide, _ = _tree()
    g = headline().reindex(wide.index)
    w, _ = nnls(wide[div].to_numpy(), g.to_numpy())
    fitted = wide[div].to_numpy() @ w
    return pd.Series(w, index=div), float(np.sqrt(np.mean((fitted - g.to_numpy()) ** 2)))


def weights_check():
    w, _ = basket_weights()
    rows = [{"code": c, "division": label(c), "estimated": round(w[c] * 100, 2),
             "published": PUBLISHED_WEIGHTS.get(c)} for c in sorted(k for k in w if len(k) == 2)]
    return pd.DataFrame(rows)


# Non-overlapping blocks that add up to the whole basket
BLOCKS = {
    "Énergie (carburants, électricité, gaz)": ["0722", "045"],
    "Alimentation": ["01"],
    "Transport hors carburants": ["07", "-0722"],
    "Logement hors énergie": ["04", "-045"],
    "Autres biens et services": ["02", "03", "05", "06", "08", "09", "10", "11", "12"],
}


def contributions():
    """Contribution of each block to headline YoY inflation, in percentage points.

    contribution_i(t) = w_i * (I_i,t - I_i,t-12) / G_t-12 * 100, with G the
    weighted sum of components, so contributions add up to headline inflation.
    """
    wide, _ = _tree()
    w, _ = basket_weights()
    div = sorted(c for c in wide.columns if len(c) == 2)
    g = sum(w[c] * wide[c] for c in div)
    out = {}
    for name, codes in BLOCKS.items():
        total = 0
        for code in codes:
            sign, c = (-1, code[1:]) if code.startswith("-") else (1, code)
            total = total + sign * w[c] * (wide[c] - wide[c].shift(12))
        out[name] = total / g.shift(12) * 100
    contrib = pd.DataFrame(out).dropna()
    contrib["Inflation totale"] = data.yoy(headline()).reindex(contrib.index)
    return contrib


# ---------------------------------------------------------------------------
# 2. Pass-through regressions (distributed lags)
# ---------------------------------------------------------------------------
def passthrough(x, y, lags=12, name_x="", name_y=""):
    """Distributed-lag regression of y on current and past x (both SA log changes).

    dlog y_t = a + sum_{k=0..L} b_k dlog x_{t-k} + e_t, HAC standard errors.
    The cumulative pass-through after k months is sum_{j<=k} b_j: the % change
    in y following a sustained 1 % change in x.
    """
    dx, dy = sa_log_change(x), sa_log_change(y)
    X = pd.concat({f"L{k}": dx.shift(k) for k in range(lags + 1)}, axis=1)
    df = pd.concat([dy.rename("y"), X], axis=1).dropna()
    model = sm.OLS(df["y"], sm.add_constant(df.drop(columns="y"))).fit(
        cov_type="HAC", cov_kwds={"maxlags": 12})
    b = model.params.drop("const").to_numpy()
    V = model.cov_params().drop(index="const", columns="const").to_numpy()
    cum, se = [], []
    for k in range(lags + 1):
        a = np.zeros(lags + 1)
        a[: k + 1] = 1
        cum.append(float(a @ b))
        se.append(float(np.sqrt(a @ V @ a)))
    cum, se = np.array(cum), np.array(se)
    # joint significance of all lag coefficients
    R = np.eye(len(model.params))[1:]
    wald = model.wald_test(R, scalar=True)
    return {
        "x": name_x, "y": name_y, "n": int(model.nobs), "lags": list(range(lags + 1)),
        "coef": b.tolist(), "cum": cum.tolist(), "lo": (cum - 1.96 * se).tolist(),
        "hi": (cum + 1.96 * se).tolist(), "final": float(cum[-1]), "final_se": float(se[-1]),
        "p_joint": float(wald.pvalue), "r2": float(model.rsquared),
    }


def passthrough_table():
    """The pass-through channels examined in the study."""
    wide, _ = _tree()
    ext = externals()
    channels = [
        (ext["brent_mad"], wide["0722"], 3, "Brent (en dirhams)", "Carburants"),
        (ext["world_food_index"], wide["01"], 12, "Prix alimentaires mondiaux", "Alimentation"),
        (ext["world_food_index"], wide["0115"], 12, "Prix alimentaires mondiaux", "Huiles et graisses"),
        (ext["world_food_index"], wide["0111"], 12, "Prix alimentaires mondiaux", "Pain et céréales"),
        (ext["gas_europe_usd"] * ext["usd_mad"], wide["0452"], 12, "Gaz (prix mondial, en dirhams)", "Gaz butane"),
        (wide["0722"], wide["01"], 12, "Carburants", "Alimentation"),
        (wide["0722"], wide["0117"], 12, "Carburants", "Légumes"),
        (wide["0722"], wide["0115"], 12, "Carburants", "Huiles et graisses"),
        (wide["0722"], wide["073"], 12, "Carburants", "Services de transport"),
        (wide["0722"], wide["0732"], 12, "Carburants", "Transport routier"),
    ]
    results = [passthrough(x, y, L, nx, ny) for x, y, L, nx, ny in channels]
    p = [r["p_joint"] for r in results]
    q = multipletests(p, method="fdr_bh")[1]
    for r, qq in zip(results, q):
        r["q_joint"] = float(qq)
    return results


# ---------------------------------------------------------------------------
# 3. Lead-lag: cross-correlation and Granger causality
# ---------------------------------------------------------------------------
def ccf(x, y, max_lag=12):
    """corr(x_t, y_{t+k}) on SA log changes; k>0 means x moves first."""
    dx, dy = sa_log_change(x), sa_log_change(y)
    df = pd.concat([dx, dy], axis=1).dropna()
    a, b = df.iloc[:, 0], df.iloc[:, 1]
    lags = list(range(-max_lag, max_lag + 1))
    vals = [float(a.corr(b.shift(-k))) for k in lags]
    return {"lags": lags, "values": vals, "band": 1.96 / np.sqrt(len(df)), "n": len(df)}


def granger(x, y, max_lag=6):
    """Does x help forecast y? Lag order chosen by AIC in a bivariate VAR."""
    from statsmodels.tsa.api import VAR
    from statsmodels.tsa.stattools import grangercausalitytests

    df = pd.concat([sa_log_change(y).rename("y"), sa_log_change(x).rename("x")], axis=1).dropna()
    order = VAR(df).select_order(max_lag).aic
    order = max(1, int(order))
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = grangercausalitytests(df[["y", "x"]], maxlag=[order])
    return {"lag": order, "p": float(res[order][0]["ssr_ftest"][1])}


def energy_spillovers():
    """CCF and Granger tests from energy prices to food and transport, with FDR control."""
    wide, _ = _tree()
    sources = {"0722": "Carburants", "045": "Énergie du logement"}
    targets = {"01": "Alimentation", "0111": "Pain et céréales", "0115": "Huiles et graisses",
               "0117": "Légumes", "0112": "Viande", "073": "Services de transport",
               "0732": "Transport routier", "11": "Restaurants et hôtels"}
    rows = []
    for s, sname in sources.items():
        for t, tname in targets.items():
            c = ccf(wide[s], wide[t])
            pos = [(k, v) for k, v in zip(c["lags"], c["values"]) if 0 <= k <= 12]
            k_best, v_best = max(pos, key=lambda kv: abs(kv[1]))
            g_fwd, g_back = granger(wide[s], wide[t]), granger(wide[t], wide[s])
            rows.append({"source": sname, "target": tname, "ccf_lag": k_best, "ccf": v_best,
                         "ccf_band": c["band"], "granger_lag": g_fwd["lag"], "granger_p": g_fwd["p"],
                         "reverse_p": g_back["p"], "ccf_curve": c})
    q = multipletests([r["granger_p"] for r in rows], method="fdr_bh")[1]
    for r, qq in zip(rows, q):
        r["granger_q"] = float(qq)
    return rows


# ---------------------------------------------------------------------------
# 4. Administered vs market prices
# ---------------------------------------------------------------------------
def price_rigidity():
    """How often each price changes: market prices move every month, administered ones rarely."""
    wide, _ = _tree()
    rows = []
    for code in ["0722", "0451", "0452", "0454", "0732", "0731", "0111", "0115", "0117", "01", "11"]:
        s = wide[code]
        ch = s.pct_change().dropna() * 100
        moved = ch.abs() > 1e-9
        rows.append({
            "code": code, "item": label(code),
            "months_changed_pct": float(moved.mean() * 100),
            "mean_abs_change_when_moved": float(ch[moved].abs().mean()) if moved.any() else 0.0,
            "yoy_peak": float(data.yoy(s).max()),
            "cumulative_since_2017": float(s.iloc[-1] - 100),
        })
    return pd.DataFrame(rows)


def price_jumps(code, threshold=3.0):
    """Months where an administered price moved by more than `threshold` %."""
    wide, _ = _tree()
    ch = wide[code].pct_change() * 100
    j = ch[ch.abs() > threshold]
    return [{"date": d.strftime("%Y-%m-%d"), "change_pct": float(v)} for d, v in j.items()]


def administered_counterfactual(start="2021-01-01"):
    """Scenario: what if household energy (electricity + butane, COICOP 045)
    had followed fuel prices from `start` instead of being administered?

    The scenario replaces the 045 index by one that grows like the fuel index
    (0722) and recomputes headline inflation with the estimated weights.
    """
    wide, _ = _tree()
    w, _ = basket_weights()
    div = sorted(c for c in wide.columns if len(c) == 2)
    g = sum(w[c] * wide[c] for c in div)
    fuel_growth = wide["0722"] / wide.loc[start, "0722"]
    scen_045 = wide["045"].copy()
    after = scen_045.index >= start
    scen_045[after] = wide.loc[start, "045"] * fuel_growth[after]
    g_scen = g + w["045"] * (scen_045 - wide["045"])
    actual, scenario = data.yoy(g), data.yoy(g_scen)
    gap = (scenario - actual).dropna()
    return {
        "dates": data.date_str(gap.index),
        "actual": actual.reindex(gap.index).round(3).tolist(),
        "scenario": scenario.reindex(gap.index).round(3).tolist(),
        "gap_peak": float(gap.max()), "gap_peak_date": gap.idxmax().strftime("%Y-%m-%d"),
        "gap_2022": float(gap.loc["2022"].mean()),
        "scenario_peak": float(scenario.max()), "actual_peak": float(actual.max()),
        "weight_045": w["045"],
    }


def butane_reform():
    """Steps in the butane price index and their effect on headline inflation."""
    wide, _ = _tree()
    w, _ = basket_weights()
    jumps = price_jumps("0452", threshold=3.0)
    g_prev = sum(w[c] * wide[c] for c in sorted(c for c in wide.columns if len(c) == 2)).shift(12)
    contrib = (w["0452"] * (wide["0452"] - wide["0452"].shift(12)) / g_prev * 100).dropna()
    return {"jumps": jumps, "weight": w["0452"],
            "contribution_dates": data.date_str(contrib.index),
            "contribution": contrib.round(3).tolist(),
            "contribution_latest": float(contrib.iloc[-1]),
            "contribution_max": float(contrib.max()), "contribution_max_date": contrib.idxmax().strftime("%Y-%m-%d")}


# ---------------------------------------------------------------------------
# 5. Core inflation and second-round effects
# ---------------------------------------------------------------------------
VOLATILE = ["01", "0722", "045"]


def core_inflation():
    """Headline vs core (excluding food and energy) inflation, re-weighted."""
    wide, _ = _tree()
    w, _ = basket_weights()
    div = sorted(c for c in wide.columns if len(c) == 2)
    g = sum(w[c] * wide[c] for c in div)
    vol = sum(w[c] * wide[c] for c in VOLATILE)
    core = (g - vol) / (1 - sum(w[c] for c in VOLATILE))
    services = sum(w[c] * wide[c] for c in ["10", "11"]) / (w["10"] + w["11"])
    df = pd.DataFrame({"headline": data.yoy(g), "core": data.yoy(core),
                       "food": data.yoy(wide["01"]), "energy": data.yoy(
                           (w["0722"] * wide["0722"] + w["045"] * wide["045"]) / (w["0722"] + w["045"])),
                       "services": data.yoy(services)}).dropna()
    peaks = {k: {"date": df[k].idxmax().strftime("%Y-%m-%d"), "value": float(df[k].max())} for k in df}

    def months_above(s, level):
        after = s[s.index >= s.idxmax()]
        below = after[after < level]
        return int(((below.index[0] - s.idxmax()).days / 30.44)) if len(below) else None

    # does energy inflation lead core inflation? (YoY levels, lags 0..12)
    lead = {k: float(df["energy"].corr(df["core"].shift(-k))) for k in range(13)}
    return {"frame": df, "peaks": peaks, "core_weight": 1 - sum(w[c] for c in VOLATILE),
            "months_core_above_3_after_peak": months_above(df["core"], 3.0),
            "months_headline_above_3_after_peak": months_above(df["headline"], 3.0),
            "energy_leads_core": lead}


def monetary_stance():
    """Policy rate, headline inflation and the resulting real rate."""
    ext = externals()
    infl = data.yoy(headline()).reindex(ext.index)
    df = pd.DataFrame({"policy_rate": ext["policy_rate"], "inflation": infl}).dropna()
    df["real_rate"] = df["policy_rate"] - df["inflation"]
    first_hike = df[df["policy_rate"].diff() > 0].index[0]
    return {"frame": df, "first_hike": first_hike.strftime("%Y-%m-%d"),
            "inflation_at_first_hike": float(df.loc[first_hike, "inflation"]),
            "min_real_rate": float(df["real_rate"].min()),
            "min_real_rate_date": df["real_rate"].idxmin().strftime("%Y-%m-%d")}


# ---------------------------------------------------------------------------
# 6. Regional exposure
# ---------------------------------------------------------------------------
def city_exposure():
    """Food weight of each city's basket vs the inflation surge it experienced."""
    df = data.load_long()
    rows = []
    for city, sub in df[df["VILLE"] != NATIONAL].groupby("VILLE"):
        wide = sub.pivot_table(index="Date", columns="coicop", values="IPC")
        gen = sub[sub["libelle"] == "GENERAL"].set_index("Date")["IPC"]
        div = sorted(c for c in wide.columns if isinstance(c, str) and len(c) == 2)
        w, _ = nnls(wide[div].to_numpy(), gen.reindex(wide.index).to_numpy())
        w = w / w.sum()
        infl = data.yoy(gen)
        shock = infl.loc[SHOCK[0]:SHOCK[1]]
        rows.append({
            "city": city,
            "food_weight": float(w[div.index("01")] * 100),
            "energy_housing_weight": float(w[div.index("04")] * 100),
            "peak_inflation": float(shock.max()),
            "peak_date": shock.idxmax().strftime("%Y-%m-%d"),
            "months_above_5": int((shock > 5).sum()),
            "mean_inflation_shock": float(shock.mean()),
            "cumulative_since_2017": float(gen.iloc[-1] - 100),
        })
    frame = pd.DataFrame(rows).sort_values("peak_inflation", ascending=False)
    rho, p = spearmanr(frame["food_weight"], frame["mean_inflation_shock"])
    nat = data.yoy(headline()).loc[SHOCK[0]:SHOCK[1]]
    disp = data.yoy(data.city_general().drop(columns=[NATIONAL])).std(axis=1).dropna()
    return {"frame": frame, "spearman_food_vs_shock": float(rho), "spearman_p": float(p),
            "national_mean_shock": float(nat.mean()),
            "dispersion_dates": data.date_str(disp.index), "dispersion": disp.round(3).tolist()}


def passthrough_controlled(x, y, control, lags=12, name_x="", name_y="", name_c=""):
    """Pass-through from x to y holding a common driver (e.g. world food prices) fixed.

    Without the control, fuel and food can co-move simply because the same global
    commodity cycle lifts both; adding the control's own distributed lags isolates
    the part of y's movement that x explains on top of it.
    """
    dx, dy, dc = sa_log_change(x), sa_log_change(y), sa_log_change(control)
    X = pd.concat({**{f"x{k}": dx.shift(k) for k in range(lags + 1)},
                   **{f"c{k}": dc.shift(k) for k in range(lags + 1)}}, axis=1)
    df = pd.concat([dy.rename("y"), X], axis=1).dropna()
    m = sm.OLS(df["y"], sm.add_constant(df.drop(columns="y"))).fit(cov_type="HAC", cov_kwds={"maxlags": 12})
    names = [f"x{k}" for k in range(lags + 1)]
    b = m.params[names].to_numpy()
    V = m.cov_params().loc[names, names].to_numpy()
    cum = np.cumsum(b)
    se = np.array([np.sqrt(np.ones(k + 1) @ V[: k + 1, : k + 1] @ np.ones(k + 1)) for k in range(lags + 1)])
    t = m.t_test(" + ".join(names) + " = 0")
    return {"x": name_x, "y": name_y, "control": name_c, "n": int(m.nobs), "lags": list(range(lags + 1)),
            "cum": cum.tolist(), "lo": (cum - 1.96 * se).tolist(), "hi": (cum + 1.96 * se).tolist(),
            "final": float(cum[-1]), "final_se": float(se[-1]), "p_cum": float(t.pvalue)}


def passthrough_robustness(targets=("01", "0117", "0115")):
    """Is the fuel -> food link stable? Re-estimate on the pre-shock sample and with fewer lags."""
    wide, _ = _tree()
    ext = externals()
    rows = []
    for code in targets:
        for end, period in [("2021-12-01", "2017-2021 (avant le choc)"), (END, "2017-2025 (complet)")]:
            for lags in (6, 12):
                r = passthrough_controlled(wide["0722"][:end], wide[code][:end], ext["world_food_index"][:end],
                                           lags, "Carburants", label(code), "Prix alimentaires mondiaux")
                rows.append({"target": label(code), "code": code, "period": period, "lags": lags, "n": r["n"],
                             "effect": r["final"], "lo": r["lo"][-1], "hi": r["hi"][-1],
                             "significant": bool(r["lo"][-1] > 0 or r["hi"][-1] < 0)})
    return pd.DataFrame(rows)
