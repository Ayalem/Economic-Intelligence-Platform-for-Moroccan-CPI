"""Policy analysis results, precomputed by `python -m research.build`."""
from flask import Blueprint, jsonify

from api.forecast import _artifact

bp = Blueprint("research", __name__, url_prefix="/api")


@bp.get("/research")
def research():
    return jsonify(_artifact("research.json"))
