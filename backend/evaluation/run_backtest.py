"""Run the full evaluation and write the JSON artifacts the API serves.

    python -m evaluation.run_backtest                  # every model + report
    python -m evaluation.run_backtest --models lstm    # recompute one model, rebuild report
    python -m evaluation.run_backtest --report-only    # rebuild report from saved runs

Raw backtest results are kept per model in artifacts/backtest/, so slow models
(LSTM) don't need to be rerun to rebuild the report.
"""
import argparse
import json
import platform
from datetime import datetime, timezone
from importlib.metadata import version

import numpy as np
import pandas as pd

import config
from core import data
from evaluation import backtest
from evaluation.stats import ljung_box
from forecasting.models import MODEL_ORDER, make_factories, select_sarima_order

ART = config.ARTIFACTS_DIR
RAW_DIR = ART / "backtest"
FUTURE_DIR = ART / "future"
SHOCK = ("2022-01-01", "2023-12-01")  # post-COVID / Ukraine-war inflation surge in Morocco
ALPHA = 0.05


def _dump(obj, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, default=_json_default)


def _json_default(o):
    if isinstance(o, (np.floating,)):
        return None if np.isnan(o) else float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, pd.Timestamp):
        return o.strftime("%Y-%m-%d")
    raise TypeError(type(o))


def _clean(x):
    """Replace NaN with None recursively so the JSON is valid."""
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_clean(v) for v in x]
    if isinstance(x, float) and np.isnan(x):
        return None
    return x


# --------------------------------------------------------------------------
# Step 1: SARIMA order selection (training data before the first origin only)
# --------------------------------------------------------------------------
def sarima_selection(y, origins, reselect=False):
    path = ART / "sarima_selection.json"
    if path.exists() and not reselect:
        return json.loads(path.read_text())
    print("Sélection de l'ordre SARIMA par AIC (données avant la 1re origine)...")
    ranked = select_sarima_order(y[:origins[0]])
    selection = {"train_end": origins[0].strftime("%Y-%m-%d"), "best": ranked[0], "top": ranked[:8]}
    _dump(selection, path)
    return selection


# --------------------------------------------------------------------------
# Step 2: backtest + future forecast per model
# --------------------------------------------------------------------------
def run_models(y, origins, keys, factories):
    for key in keys:
        print(f"Backtest {key} ({len(origins)} origines)...")
        raw = backtest.run_model(y, factories[key], origins, key=key)
        RAW_DIR.mkdir(parents=True, exist_ok=True)
        raw.to_csv(RAW_DIR / f"{key}.csv", index=False)

        print(f"  Prévision future {key} (modèle réestimé sur toutes les données)...")
        model = factories[key]().fit(y)
        fc = model.predict(config.FUTURE_HORIZON)
        idx = pd.date_range(y.index[-1] + pd.DateOffset(months=1), periods=config.FUTURE_HORIZON, freq="MS")
        _dump({
            "model": model.describe(),
            "dates": data.date_str(idx),
            "mean": fc.mean.tolist(),
            "lower": {str(lv): v.tolist() for lv, v in fc.lower.items()},
            "upper": {str(lv): v.tolist() for lv, v in fc.upper.items()},
        }, FUTURE_DIR / f"{key}.json")


def load_raw():
    raw = {}
    for key in MODEL_ORDER:
        path = RAW_DIR / f"{key}.csv"
        if path.exists():
            df = pd.read_csv(path, parse_dates=["origin", "target"])
            raw[key] = df
    return raw


# --------------------------------------------------------------------------
# Step 3: report
# --------------------------------------------------------------------------
def regime_metrics(df):
    in_shock = df["target"].between(*SHOCK)
    out = {}
    for name, mask in (("shock", in_shock), ("calm", ~in_shock)):
        g = df[mask]
        out[name] = {
            str(h): {
                "RMSE": float(np.sqrt(np.mean(gh["error"] ** 2))),
                "coverage95": float(np.mean((gh["actual"] >= gh["lo95"]) & (gh["actual"] <= gh["hi95"])) * 100),
                "n": int(len(gh)),
            }
            for h, gh in g.groupby("h") if h in config.REPORT_HORIZONS
        }
        cov = (g["actual"] >= g["lo95"]) & (g["actual"] <= g["hi95"])
        out[name]["all"] = {"coverage95": float(cov.mean() * 100) if len(g) else None, "n": int(len(g))}
    return out


def build_report(y, raw, labels, selection):
    models = [k for k in MODEL_ORDER if k in raw]
    per_model = {}
    for key in models:
        df = raw[key]
        by_h = backtest.metrics_by_horizon(df)
        one_step = df[df["h"] == 1].sort_values("target")["error"]
        per_model[key] = {
            "label": labels[key]["label"],
            "family": labels[key]["family"],
            "spec": labels[key].get("spec", ""),
            "by_horizon": by_h,
            "avg": {
                "RMSE": float(np.mean([r["RMSE"] for r in by_h])),
                "MASE": float(np.mean([r["MASE"] for r in by_h])),
                "MAPE": float(np.mean([r["MAPE"] for r in by_h])),
                "coverage95": float(np.mean([r["coverage95"] for r in by_h])),
                "coverage80": float(np.mean([r["coverage80"] for r in by_h])),
            },
            "ljung_box_1step": ljung_box(one_step),
            "regimes": regime_metrics(df),
        }

    dm = {str(h): backtest.dm_matrix(raw, models, h) for h in config.REPORT_HORIZONS}
    ranking = {}
    for h in config.REPORT_HORIZONS:
        row = sorted(models, key=lambda k: per_model[k]["by_horizon"][h - 1]["RMSE"])
        ranking[str(h)] = row

    paths = {}
    for key in models:
        df = raw[key]
        paths[key] = {}
        for h in config.REPORT_HORIZONS:
            g = df[df["h"] == h].sort_values("target")
            paths[key][str(h)] = {
                "dates": data.date_str(g["target"]),
                "actual": g["actual"].tolist(),
                "mean": g["mean"].tolist(),
                "lower95": g["lo95"].tolist(),
                "upper95": g["hi95"].tolist(),
            }

    conclusion = write_conclusion(models, per_model, dm, ranking)
    origins = sorted(raw[models[0]]["origin"].unique())
    return {
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "protocol": {
            "series": "IPC national général (base 2017=100, rétropolé avec la base 2006)",
            "data_start": data.date_str(y.index[:1])[0],
            "data_end": data.date_str(y.index[-1:])[0],
            "n_obs": int(len(y)),
            "n_origins": len(origins),
            "first_origin": pd.Timestamp(origins[0]).strftime("%Y-%m-%d"),
            "last_origin": pd.Timestamp(origins[-1]).strftime("%Y-%m-%d"),
            "max_horizon": config.MAX_HORIZON,
            "report_horizons": config.REPORT_HORIZONS,
            "interval_levels": config.INTERVAL_LEVELS,
            "window": "expanding",
            "shock_period": list(SHOCK),
            "sarima_selection": selection,
            "chain_factor": data.chain_factor(),
            "python": platform.python_version(),
            "versions": {p: version(p) for p in ["statsmodels", "prophet", "tensorflow", "scikit-learn"]},
        },
        "models": models,
        "per_model": per_model,
        "ranking": ranking,
        "dm": dm,
        "paths": paths,
        "conclusion": conclusion,
    }


def fr(x, d=2):
    """French number formatting: 0,69."""
    return f"{x:.{d}f}".replace(".", ",")


def fr_pct(x):
    return f"{x * 100:.0f} %"


def _fmt_list(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " et " + names[-1]


def write_conclusion(models, per_model, dm, ranking):
    """Turn the numbers into findings, using only statistically supported claims."""
    label = {k: per_model[k]["label"] for k in models}
    idx = {k: i for i, k in enumerate(models)}
    baselines = [k for k in ("naive", "snaive") if k in models]
    findings = []

    significant = []
    for h in config.REPORT_HORIZONS:
        hs = str(h)
        best = ranking[hs][0]
        rm = per_model[best]["by_horizon"][h - 1]
        base = min(baselines, key=lambda k: per_model[k]["by_horizon"][h - 1]["RMSE"]) if baselines else None
        text = (f"À {h} mois, le meilleur modèle est {label[best]} "
                f"(RMSE {fr(rm['RMSE'])} {'point' if rm['RMSE'] < 2 else 'points'} d'indice, MAPE {fr(rm['MAPE'])} %).")
        if base and base != best:
            cell = dm[hs][idx[best]][idx[base]]
            gain = 1 - rm["RMSE"] / per_model[base]["by_horizon"][h - 1]["RMSE"]
            p = cell["p"] if cell and cell["p"] is not None else float("nan")
            if p < ALPHA:
                significant.append(h)
                text += (f" Il réduit le RMSE de {fr_pct(gain)} par rapport à la meilleure référence "
                         f"({label[base]}), et l'écart est significatif (DM, p = {fr(p, 3)}).")
            else:
                text += (f" Son gain de {fr_pct(gain)} sur la référence {label[base]} n'est pas "
                         f"statistiquement significatif (DM, p = {fr(p)}).")
        elif base == best:
            text += " Aucun modèle ne fait mieux que cette référence simple."
        ties = [k for k in ranking[hs][1:]
                if (c := dm[hs][idx[k]][idx[best]]) and c["p"] is not None and c["p"] >= ALPHA]
        if ties:
            verb = "ne se distinguent" if len(ties) > 1 else "ne se distingue"
            text += f" {_fmt_list([label[k] for k in ties])} {verb} pas significativement de lui."
        findings.append({"horizon": h, "best": best, "baseline": base, "significant": h in significant, "text": text})

    calibration = []
    for k in models:
        avg = per_model[k]["avg"]["coverage95"]
        calm = per_model[k]["regimes"]["calm"]["all"]["coverage95"]
        shock = per_model[k]["regimes"]["shock"]["all"]["coverage95"]
        if 85 <= avg <= 99.5:
            status = "bien calibrés"
        elif calm >= 85:
            status = "corrects hors choc, mais beaucoup trop étroits pendant le choc"
        else:
            status = "trop étroits, même hors période de choc"
        calibration.append(
            f"{label[k]} : intervalles à 95 % {status} (couverture réelle {avg:.0f} % : "
            f"{calm:.0f} % hors choc, {shock:.0f} % pendant le choc 2022-2023)."
        )

    autocorr = [label[k] for k in models if per_model[k]["ljung_box_1step"].get(12, 1) < ALPHA]
    diagnostics = (f"Les erreurs à 1 mois de {_fmt_list(autocorr)} restent autocorrélées (Ljung-Box, lag 12, p < 0,05) : "
                   "une partie de la dynamique n'est pas captée." if autocorr else
                   "Aucune autocorrélation résiduelle significative dans les erreurs à 1 mois (Ljung-Box, lag 12).")

    shock_note = []
    for k in models:
        reg = per_model[k]["regimes"]
        if "1" in reg["shock"] and "1" in reg["calm"]:
            shock_note.append((k, reg["shock"]["1"]["RMSE"] / reg["calm"]["1"]["RMSE"]))
    shock_text = ""
    if shock_note:
        lo = min(r for _, r in shock_note)
        hi = max(r for _, r in shock_note)
        shock_text = (f"Pendant le choc inflationniste 2022-2023, l'erreur à 1 mois est {fr(lo, 1)} à {fr(hi, 1)} fois "
                      "plus élevée qu'en période calme, selon le modèle : aucun modèle univarié n'anticipe un choc "
                      "d'origine externe (énergie, matières premières).")

    overall = min(models, key=lambda k: per_model[k]["avg"]["MASE"])
    if not significant:
        headline = (f"Aucun modèle ne bat de façon statistiquement significative la prévision naïve (« le mois prochain "
                    f"ressemblera à ce mois-ci »), quel que soit l'horizon. {label[overall]} obtient le MASE moyen le plus "
                    f"faible ({fr(per_model[overall]['avg']['MASE'])}), mais ses gains restent dans la marge d'incertitude.")
    else:
        hs_txt = _fmt_list([f"{h} mois" for h in significant])
        headline = (f"Des gains significatifs sur la meilleure référence n'apparaissent qu'à {hs_txt}. "
                    f"Sur l'ensemble des horizons, {label[overall]} obtient le MASE moyen le plus faible "
                    f"({fr(per_model[overall]['avg']['MASE'])}).")

    return {
        "headline": headline,
        "by_horizon": findings,
        "calibration": calibration,
        "diagnostics": diagnostics,
        "shock": shock_text,
        "limitations": [
            "Une seule série (IPC national) et 48 origines : la puissance des tests DM reste limitée, surtout à 12 mois.",
            "Les erreurs à horizon h > 1 se chevauchent entre origines ; le test DM en tient compte (variance de long terme), "
            "mais les p-values restent approximatives.",
            "Les modèles sont univariés : ils ignorent les prix de l'énergie, le taux de change ou la politique monétaire "
            "(Bank Al-Maghrib), qui expliquent une grande partie du choc 2022-2023.",
            "La série 2007-2016 est rétropolée depuis l'ancienne base 2006 (coefficient de raccordement sur la moyenne 2017).",
            "Les intervalles du LSTM sont une approximation gaussienne fondée sur les résidus d'apprentissage.",
            "Plusieurs tests DM sont menés (6 modèles × 4 horizons) sans correction pour comparaisons multiples : "
            "une p-value proche de 0,05 doit être lue avec prudence.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--models", nargs="*", default=MODEL_ORDER, choices=MODEL_ORDER)
    parser.add_argument("--report-only", action="store_true")
    parser.add_argument("--reselect-sarima", action="store_true")
    parser.add_argument("--lstm-seeds", type=int, default=3)
    args = parser.parse_args()

    y = data.national_series()
    origins = backtest.origins_for(y)
    selection = sarima_selection(y, origins, args.reselect_sarima)
    best = selection["best"]
    factories = make_factories(best["order"], best["seasonal_order"], lstm_seeds=args.lstm_seeds)

    if not args.report_only:
        run_models(y, origins, args.models, factories)

    raw = load_raw()
    if not raw:
        raise SystemExit("Aucun résultat de backtest trouvé : lancez d'abord sans --report-only.")
    labels = {k: factories[k]().describe() for k in raw}
    report = build_report(y, raw, labels, selection)
    _dump(_clean(report), ART / "evaluation.json")
    print(f"Rapport écrit dans {ART / 'evaluation.json'}")
    print(report["conclusion"]["headline"])
    for f in report["conclusion"]["by_horizon"]:
        print(" -", f["text"])


if __name__ == "__main__":
    main()
