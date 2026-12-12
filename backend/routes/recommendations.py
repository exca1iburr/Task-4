"""Recommendation generation endpoint."""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request

from backend.database.db import get_feedback_summary
from backend.recommender.profile_builder import ValidationError
from backend.recommender.ranking import recommend
from backend.services.metadata_service import resolve_external_tracks

recommendations_bp = Blueprint("recommendations", __name__)


def _parse_optional_bool(value: object, field_name: str, default: bool | None) -> bool | None:
    if value is None:
        return default
    if not isinstance(value, bool):
        raise ValidationError(f"'{field_name}' must be a boolean.")
    return value


@recommendations_bp.post("/api/recommend")
def recommend_route():
    """Generate ranked, explained recommendations from reference tracks and user preferences."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object."}), 400

    track_ids = data.get("track_ids")
    if not isinstance(track_ids, list):
        return jsonify({"error": "'track_ids' must be a list of track ID strings."}), 400

    catalogue = current_app.config["CATALOGUE"]
    db_path = current_app.config["DATABASE_PATH"]
    session_id = str(data.get("session_id", "default")).strip() or "default"

    try:
        use_feedback = _parse_optional_bool(data.get("use_feedback"), "use_feedback", True)
        exclude_ref_tracks = _parse_optional_bool(
            data.get("exclude_reference_tracks"), "exclude_reference_tracks", True
        )
        exclude_ref_artists = _parse_optional_bool(
            data.get("exclude_reference_artists"), "exclude_reference_artists", None
        )
        exclude_explicit = _parse_optional_bool(
            data.get("exclude_explicit"), "exclude_explicit", False
        )

        feedback_summary = get_feedback_summary(db_path, session_id=session_id)
        liked_ids = feedback_summary["liked"] if use_feedback else []
        disliked_ids = feedback_summary["disliked"] if use_feedback else []
        hidden_ids = feedback_summary["hidden"] if use_feedback else []

        default_limit = int(current_app.config.get("DEFAULT_RECOMMENDATION_LIMIT", 10))
        limit = data.get("limit", default_limit)
        max_limit = int(current_app.config.get("MAX_RECOMMENDATION_LIMIT", 50))
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1 or limit > max_limit:
            raise ValidationError(f"'limit' must be an integer between 1 and {max_limit}.")

        external_seeds = data.get("external_seeds")
        external_tracks = resolve_external_tracks(
            catalogue=catalogue,
            db_path=db_path,
            track_ids=track_ids,
            external_seeds=external_seeds if isinstance(external_seeds, list) else None,
            enrich_missing_tags=False,
        )

        result = recommend(
            catalogue=catalogue,
            track_ids=track_ids,
            adjustments=data.get("adjustments"),
            target_values=data.get("target_values"),
            directions=data.get("directions"),
            feature_weights=data.get("feature_weights"),
            preferred_tags=data.get("preferred_tags"),
            kept_tags=data.get("kept_tags"),
            excluded_tags=data.get("excluded_tags"),
            discovery_level=data.get("discovery_level", "balanced"),
            limit=limit,
            exclude_reference_tracks=bool(exclude_ref_tracks),
            exclude_reference_artists=exclude_ref_artists,
            exclude_explicit=bool(exclude_explicit),
            alpha=data.get("alpha", 0.75),
            beta=data.get("beta", 0.25),
            liked_track_ids=liked_ids,
            disliked_track_ids=disliked_ids,
            hidden_track_ids=hidden_ids,
            external_tracks=external_tracks,
        )
    except ValidationError as exc:
        return jsonify({"error": str(exc)}), 400

    result["feedback_state"] = {
        "by_track": feedback_summary["by_track"],
        "saved_ids": feedback_summary["saved_ids"],
    }
    return jsonify(result), 200
