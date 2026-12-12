"""Metadata inspection, external seed resolution, and reference-song analysis service."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any, Iterable

from backend.database.db import cache_external_tracks, get_external_tracks
from backend.recommender.preprocessing import CatalogueIndex
from backend.recommender.profile_builder import build_reference_profile
from backend.services.musicbrainz_service import enrich_musicbrainz_recording


def get_catalogue_capabilities(catalogue: CatalogueIndex) -> dict[str, Any]:
    """Return available numerical features, genre counts, and dataset limitations."""
    genre_counter: Counter[str] = Counter()
    for tags in catalogue.genre_tags:
        genre_counter.update(tags)

    genres = [
        {"tag": tag, "count": count}
        for tag, count in genre_counter.most_common()
    ]

    return {
        "catalogue_tracks": catalogue.size,
        "feature_names": catalogue.feature_names,
        "features": catalogue.feature_metadata,
        "genres": genres,
        "total_genres": len(genres),
        "missing_from_dataset": ["mood_tags", "album_artwork_url"],
    }


def resolve_external_tracks(
    catalogue: CatalogueIndex,
    db_path: Path | str,
    track_ids: Iterable[str],
    external_seeds: list[dict[str, Any]] | None = None,
    enrich_missing_tags: bool = False,
) -> dict[str, dict[str, Any]]:
    """Resolve external (non-catalogue) seed IDs from request payload and SQLite cache."""
    missing_from_catalogue = [
        str(tid).strip()
        for tid in track_ids
        if str(tid).strip() and not catalogue.has_track(str(tid).strip())
    ]
    if not missing_from_catalogue:
        return {}

    resolved: dict[str, dict[str, Any]] = get_external_tracks(db_path, missing_from_catalogue)

    if external_seeds:
        to_cache: list[dict[str, Any]] = []
        for item in external_seeds:
            if not isinstance(item, dict):
                continue
            tid = str(item.get("track_id", "")).strip()
            if tid and tid in missing_from_catalogue and tid not in resolved:
                normalized = {
                    "track_id": tid,
                    "mbid": str(item.get("mbid") or tid.removeprefix("mb:")),
                    "source": str(item.get("source") or "musicbrainz"),
                    "has_audio_features": False,
                    "title": str(item.get("title", "")),
                    "artists": str(item.get("artists", "")),
                    "primary_artist": str(item.get("primary_artist") or item.get("artists", "")),
                    "album": str(item.get("album", "")),
                    "duration_ms": item.get("duration_ms"),
                    "genre_tags": list(item.get("genre_tags") or []),
                    "external_url": item.get("external_url"),
                    "features": {},
                }
                if normalized["title"] and normalized["artists"]:
                    resolved[tid] = normalized
                    to_cache.append(normalized)
        if to_cache:
            cache_external_tracks(db_path, to_cache)

    if enrich_missing_tags:
        enriched_to_cache: list[dict[str, Any]] = []
        for tid in missing_from_catalogue:
            rec = resolved.get(tid)
            if rec and tid.startswith("mb:") and not rec.get("genre_tags"):
                updated = enrich_musicbrainz_recording(tid, existing=rec)
                if updated:
                    resolved[tid] = updated
                    enriched_to_cache.append(updated)
        if enriched_to_cache:
            cache_external_tracks(db_path, enriched_to_cache)

    return resolved


def analyse_reference_tracks(
    catalogue: CatalogueIndex,
    track_ids: Iterable[str],
    external_tracks: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Retrieve available features for selected local and/or external reference songs."""
    ref_profile = build_reference_profile(catalogue, track_ids, external_tracks=external_tracks)
    ext_map = external_tracks or {}

    tracks: list[dict[str, Any]] = []
    for tid in ref_profile.track_ids:
        if catalogue.has_track(tid):
            rec = catalogue.get_track_record(tid)
            rec["source"] = "local"
            rec["has_audio_features"] = True
            tracks.append(rec)
        elif tid in ext_map:
            tracks.append(ext_map[tid])

    return {
        "track_ids": ref_profile.track_ids,
        "tracks": tracks,
        "aggregated_profile": {
            "raw_mean": {k: round(v, 4) for k, v in ref_profile.raw_mean.items()},
            "tag_frequencies": {k: round(v, 4) for k, v in ref_profile.tag_frequencies.items()},
            "baseline_source": ref_profile.baseline_source,
            "baseline_note": ref_profile.baseline_note,
        },
        "available_features": {
            feat: catalogue.feature_metadata[feat]
            for feat in catalogue.feature_names
        },
    }
