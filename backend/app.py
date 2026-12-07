"""Flask API for the Moroccan CPI economic intelligence platform.

Run from anywhere:  python backend/app.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from flask import Flask, jsonify  # noqa: E402
from flask_cors import CORS  # noqa: E402

import config  # noqa: E402
from api import analysis, eda, errors, forecast, research  # noqa: E402


def create_app():
    app = Flask(__name__)
    app.json.ensure_ascii = False
    app.json.sort_keys = False
    CORS(app, origins=config.CORS_ORIGINS)

    for bp in (eda.meta_bp, eda.bp, analysis.bp, forecast.bp, research.bp):
        app.register_blueprint(bp)
    errors.register(app)

    @app.get("/")
    def index():
        return jsonify({
            "name": "API IPC Maroc",
            "endpoints": sorted(str(r) for r in app.url_map.iter_rules() if str(r).startswith("/api")),
        })

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=config.API_PORT)
