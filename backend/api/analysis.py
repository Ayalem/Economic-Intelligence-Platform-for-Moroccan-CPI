from flask import Blueprint, jsonify, request

from api.errors import ApiError
from core import clustering, correlation
from core.constants import COICOP_TO_LIBELLE

bp = Blueprint("analysis", __name__, url_prefix="/api")


@bp.get("/correlation/matrix")
def correlation_matrix():
    transform = request.args.get("transform", "yoy")
    if transform not in correlation.TRANSFORMS:
        raise ApiError(f"transform doit être l'une de : {', '.join(correlation.TRANSFORMS)}")
    return jsonify(correlation.matrix(transform))


@bp.get("/correlation/pair")
def correlation_pair():
    a, b = request.args.get("a", ""), request.args.get("b", "")
    for code in (a, b):
        if code not in COICOP_TO_LIBELLE:
            raise ApiError(f"Code COICOP invalide : '{code}' (attendu : 01 à 12)")
    if a == b:
        raise ApiError("Choisissez deux catégories différentes")
    return jsonify(correlation.pair(a, b))


@bp.get("/clustering/<kind>")
def get_clusters(kind):
    if kind not in ("categories", "cities"):
        raise ApiError("kind doit être 'categories' ou 'cities'", 404)
    return jsonify(clustering.cluster(kind))
