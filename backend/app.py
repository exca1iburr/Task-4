"""Flask application factory and entrypoint for TuneMatch."""

from __future__ import annotations

import os
from typing import Any

from flask import Flask, jsonify
from flask_cors import CORS

from backend.config import Config
from backend.database.db import init_db
from backend.recommender.preprocessing import load_catalogue
from backend.routes.feedback import feedback_bp
from backend.routes.recommendations import recommendations_bp
from backend.routes.songs import songs_bp


def create_app(config_overrides: dict[str, Any] | None = None) -> Flask:
    """Create and configure the TuneMatch Flask application."""
    app = Flask(__name__)
    app.config.from_object(Config)
    if config_overrides:
        app.config.update(config_overrides)

    CORS(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})

    if "CATALOGUE" not in app.config:
        app.config["CATALOGUE"] = load_catalogue(
            catalogue_path=app.config["CATALOGUE_PATH"],
            metadata_path=app.config.get("FEATURE_METADATA_PATH"),
        )

    init_db(app.config["DATABASE_PATH"])

    app.register_blueprint(songs_bp)
    app.register_blueprint(recommendations_bp)
    app.register_blueprint(feedback_bp)

    @app.get("/api/health")
    def health_check():
        catalogue = app.config["CATALOGUE"]
        return jsonify({"status": "ok", "catalogue_tracks": catalogue.size}), 200

    @app.errorhandler(404)
    def handle_not_found(_err):
        return jsonify({"error": "Endpoint not found."}), 404

    @app.errorhandler(405)
    def handle_method_not_allowed(_err):
        return jsonify({"error": "HTTP method not allowed."}), 405

    @app.errorhandler(500)
    def handle_server_error(_err):
        return jsonify({"error": "Internal server error."}), 500

    return app


if __name__ == "__main__":
    application = create_app()
    port = int(os.getenv("FLASK_PORT", "5000"))
    application.run(host="127.0.0.1", port=port, debug=os.getenv("FLASK_ENV") == "development")
