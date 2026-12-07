from flask import Blueprint, jsonify

from core import kpis
from core.constants import CATEGORIES, CITY_MAP, NATIONAL

bp = Blueprint("eda", __name__, url_prefix="/api/eda")


@bp.get("/kpis")
def get_kpis():
    return jsonify(kpis.kpis())


@bp.get("/series/cities")
def city_series():
    return jsonify(kpis.city_series())


@bp.get("/series/categories")
def category_series():
    return jsonify(kpis.category_series())


@bp.get("/inflation")
def national_inflation():
    return jsonify(kpis.national_inflation())


meta_bp = Blueprint("meta", __name__, url_prefix="/api")


@meta_bp.get("/health")
def health():
    return jsonify({"status": "ok"})


@meta_bp.get("/meta")
def meta():
    return jsonify({
        "categories": CATEGORIES,
        "cities": sorted(c for c in CITY_MAP.values() if c != NATIONAL),
    })
