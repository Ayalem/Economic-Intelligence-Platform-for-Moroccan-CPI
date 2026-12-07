"""Forecast endpoints. Results are precomputed by `python -m evaluation.run_backtest`."""
import json
from functools import lru_cache

from flask import Blueprint, jsonify

import config
from api.errors import ApiError
from core import data

bp = Blueprint("forecast", __name__, url_prefix="/api")

MISSING = ("Résultats absents. Lancez `python -m evaluation.run_backtest` et "
           "`python -m research.build` dans le dossier backend.")


@lru_cache(maxsize=16)
def _read(path, mtime):
    return json.loads(path.read_text(encoding="utf-8"))


def _artifact(*parts):
    path = config.ARTIFACTS_DIR.joinpath(*parts)
    if not path.exists():
        raise ApiError(MISSING, 503)
    return _read(path, path.stat().st_mtime)


@bp.get("/evaluation")
def evaluation():
    report = dict(_artifact("evaluation.json"))
    report.pop("paths", None)  # heavy; served per model below
    return jsonify(report)


@bp.get("/forecast/models")
def models():
    report = _artifact("evaluation.json")
    return jsonify([
        {"key": k, "label": report["per_model"][k]["label"],
         "family": report["per_model"][k]["family"], "spec": report["per_model"][k]["spec"]}
        for k in report["models"]
    ])


@bp.get("/forecast/<model>")
def forecast(model):
    report = _artifact("evaluation.json")
    if model not in report["models"]:
        raise ApiError(f"Modèle inconnu : {model}", 404)
    history = data.national_series()
    pm = report["per_model"][model]
    return jsonify({
        "model": {"key": model, "label": pm["label"], "family": pm["family"], "spec": pm["spec"]},
        "history": {"dates": data.date_str(history.index), "values": history.round(3).tolist()},
        "future": _artifact("future", f"{model}.json"),
        "backtest": report["paths"][model],
        "metrics": pm["by_horizon"],
        "avg": pm["avg"],
    })
