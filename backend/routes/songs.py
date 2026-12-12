"""Song search, catalogue capability, and track analysis endpoints."""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify, request
import requests

from backend.database.db import cache_external_tracks
from backend.recommender.profile_builder import ValidationError
from backend.services.metadata_service import (
    analyse_reference_tracks,
    get_catalogue_capabilities,
    resolve_external_tracks,
)
from backend.services.musicbrainz_service import search_musicbrainz_recordings
from backend.services.song_search import search_songs

songs_bp = Blueprint("songs", __name__)


@songs_bp.get("/api/songs/search")
def search_songs_route():
    """Search the local music catalogue by song title and/or artist, with MusicBrainz fallback."""
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify({"error": "Query parameter 'q' is required and cannot be empty."}), 400

    raw_limit = request.args.get("limit", "20")
    try:
        limit = int(raw_limit)
    except ValueError:
        return jsonify({"error": "'limit' must be an integer."}), 400

    max_limit = int(current_app.config.get("MAX_SEARCH_LIMIT", 50))
    if limit < 1 or limit > max_limit:
        return jsonify({"error": f"'limit' must be between 1 and {max_limit}."}), 400

    fallback_param = request.args.get("fallback", "true").strip().lower()
    use_fallback = fallback_param not in {"false", "0", "no"}

    catalogue = current_app.config["CATALOGUE"]
    results = search_songs(catalogue, query=query, limit=limit)
    for item in results:
        item["source"] = "local"
        item["has_audio_features"] = True

    payload: dict = {
        "query": query,
        "count": len(results),
        "results": results,
        "external_count": 0,
        "external_results": [],
    }
    if not results:
        if use_fallback:
            try:
                mb_results = search_musicbrainz_recordings(query=query, limit=min(limit, 8))
                if mb_results:
                    cache_external_tracks(current_app.config["DATABASE_PATH"], mb_results)
                    payload["external_count"] = len(mb_results)
                    payload["external_results"] = mb_results
                    payload["message"] = (
                        f"No exact match for '{query}' in the local catalogue. "
                        "Showing MusicBrainz metadata matches (tag-based steering only; no measured audio features)."
                    )
                else:
                    payload["message"] = (
                        f"No songs matching '{query}' were found in the local catalogue or MusicBrainz."
                    )
            except requests.RequestException:
                payload["external_error"] = "MusicBrainz fallback lookup is currently unreachable."
                payload["message"] = (
                    f"No songs matching '{query}' were found in the local catalogue, "
                    "and external MusicBrainz lookup could not be reached."
                )
        else:
            payload["message"] = f"No songs matching '{query}' were found in the local catalogue."
    return jsonify(payload), 200


@songs_bp.get("/api/catalogue/info")
def catalogue_info_route():
    """Return available features, genre tags, and dataset metadata."""
    catalogue = current_app.config["CATALOGUE"]
    return jsonify(get_catalogue_capabilities(catalogue)), 200


@songs_bp.post("/api/analyse")
def analyse_songs_route():
    """Return available dataset features and aggregated profile for selected reference tracks."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object."}), 400

    track_ids = data.get("track_ids")
    if not isinstance(track_ids, list):
        return jsonify({"error": "'track_ids' must be a list of track ID strings."}), 400

    catalogue = current_app.config["CATALOGUE"]
    db_path = current_app.config["DATABASE_PATH"]
    external_seeds = data.get("external_seeds")
    external_tracks = resolve_external_tracks(
        catalogue=catalogue,
        db_path=db_path,
        track_ids=track_ids,
        external_seeds=external_seeds if isinstance(external_seeds, list) else None,
        enrich_missing_tags=True,
    )
    try:
        analysis = analyse_reference_tracks(
            catalogue,
            track_ids,
            external_tracks=external_tracks,
        )
    except ValidationError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify(analysis), 200
