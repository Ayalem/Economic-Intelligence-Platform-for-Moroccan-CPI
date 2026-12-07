"""Consistent JSON error responses."""
from flask import jsonify


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


def register(app):
    @app.errorhandler(ApiError)
    def handle_api_error(err):
        return jsonify({"error": err.message}), err.status

    @app.errorhandler(404)
    def not_found(_):
        return jsonify({"error": "Ressource introuvable"}), 404

    @app.errorhandler(Exception)
    def unexpected(err):
        app.logger.exception(err)
        return jsonify({"error": "Erreur interne du serveur"}), 500
