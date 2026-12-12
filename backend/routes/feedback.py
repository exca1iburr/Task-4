"""User feedback and saved tracks endpoints backed by SQLite."""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request

from backend.database.db import (
    get_feedback_summary,
    get_saved_tracks,
    record_feedback,
    remove_saved_track,
)

feedback_bp = Blueprint("feedback", __name__)


@feedback_bp.post("/api/feedback")
def post_feedback_route():
    """Store a like, dislike, hide, save, or clear action for a track."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object."}), 400

    track_id = str(data.get("track_id", "")).strip()
    feedback_val = str(data.get("feedback", "")).strip().lower()
    session_id = str(data.get("session_id", "default")).strip() or "default"

    if not track_id:
        return jsonify({"error": "'track_id' is required."}), 400
    if not feedback_val:
        return jsonify({"error": "'feedback' is required."}), 400

    catalogue = current_app.config["CATALOGUE"]
    if not catalogue.has_track(track_id):
        return jsonify({"error": f"Track '{track_id}' was not found in the catalogue."}), 404

    track_record = catalogue.get_track_record(track_id)
    db_path = current_app.config["DATABASE_PATH"]

    try:
        summary = record_feedback(
            db_path=db_path,
            track_record=track_record,
            feedback_value=feedback_val,
            session_id=session_id,
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify(
        {
            "status": "ok",
            "track_id": track_id,
            "feedback": feedback_val,
            "feedback_state": summary,
        }
    ), 200


@feedback_bp.get("/api/feedback")
def get_feedback_route():
    """Return current session feedback and saved track IDs."""
    session_id = request.args.get("session_id", "default").strip() or "default"
    db_path = current_app.config["DATABASE_PATH"]
    return jsonify(get_feedback_summary(db_path, session_id=session_id)), 200


@feedback_bp.get("/api/saved")
def get_saved_route():
    """Return saved recommendations for the session."""
    session_id = request.args.get("session_id", "default").strip() or "default"
    db_path = current_app.config["DATABASE_PATH"]
    catalogue = current_app.config["CATALOGUE"]

    saved = get_saved_tracks(db_path, session_id=session_id)
    enriched = []
    for item in saved:
        tid = item["track_id"]
        if catalogue.has_track(tid):
            rec = catalogue.get_track_record(tid)
            enriched.append({**item, "features": rec["features"], "popularity": rec["popularity"]})
        else:
            enriched.append(item)

    return jsonify({"count": len(enriched), "saved": enriched}), 200


@feedback_bp.delete("/api/saved/<track_id>")
def delete_saved_route(track_id: str):
    """Remove a track from saved_tracks."""
    session_id = request.args.get("session_id", "default").strip() or "default"
    db_path = current_app.config["DATABASE_PATH"]
    removed = remove_saved_track(db_path, track_id=track_id.strip(), session_id=session_id)
    if not removed:
        return jsonify({"error": f"Saved track '{track_id}' not found."}), 404
    return jsonify({"status": "ok", "track_id": track_id}), 200
