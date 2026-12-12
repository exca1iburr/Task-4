"""Candidate filtering, discovery-aware ranking, diversity reranking, and recommendation API."""

from __future__ import annotations

from typing import Any, Iterable

import numpy as np

from backend.recommender.explanations import generate_explanation
from backend.recommender.preprocessing import CatalogueIndex
from backend.recommender.profile_builder import ValidationError, build_target_profile
from backend.recommender.similarity import (
    build_target_tag_weights,
    combine_similarity_scores,
    compute_weighted_euclidean_distance,
    compute_weighted_jaccard,
    distance_to_similarity,
)

VALID_DISCOVERY_LEVELS = frozenset({"familiar", "balanced", "exploratory"})


def _validate_limit(limit: int) -> int:
    if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1 or limit > 100:
        raise ValidationError(f"'limit' must be an integer between 1 and 100, got {limit}.")
    return limit


def _normalize_id_set(track_ids: Iterable[str] | None) -> set[str]:
    if not track_ids:
        return set()
    return {str(tid).strip() for tid in track_ids if str(tid).strip()}


def _greedy_diverse_select(
    candidate_indices: np.ndarray,
    strategy_scores: np.ndarray,
    catalogue: CatalogueIndex,
    limit: int,
    max_per_artist: int,
    genre_repeat_penalty: float,
) -> list[int]:
    """Select top-k indices while capping repeated primary artists and softening genre monotony."""
    order = candidate_indices[np.argsort(-strategy_scores[candidate_indices])]
    chosen: list[int] = []
    artist_counts: dict[str, int] = {}
    genre_counts: dict[str, int] = {}
    deferred: list[int] = []

    pool = list(order[: max(limit * 20, 200)])
    remaining = list(pool)

    while len(chosen) < limit and remaining:
        best_pos: int | None = None
        best_adjusted = -float("inf")
        best_list_idx = -1

        scan_window = min(len(remaining), max(limit * 4, 40))
        for list_idx in range(scan_window):
            pos = remaining[list_idx]
            artist = str(catalogue.tracks_df.iloc[pos]["primary_artist"]).strip().lower()
            if artist_counts.get(artist, 0) >= max_per_artist:
                continue

            tags = catalogue.genre_tags[pos]
            primary_genre = min(tags) if tags else ""
            g_pen = genre_repeat_penalty * genre_counts.get(primary_genre, 0) if primary_genre else 0.0
            adjusted = float(strategy_scores[pos]) - g_pen

            if adjusted > best_adjusted:
                best_adjusted = adjusted
                best_pos = pos
                best_list_idx = list_idx

        if best_pos is None:
            # Move first candidate to deferred if blocked solely by artist cap
            deferred.append(remaining.pop(0))
            continue

        remaining.pop(best_list_idx)
        chosen.append(best_pos)
        artist = str(catalogue.tracks_df.iloc[best_pos]["primary_artist"]).strip().lower()
        artist_counts[artist] = artist_counts.get(artist, 0) + 1
        tags = catalogue.genre_tags[best_pos]
        if tags:
            primary_genre = min(tags)
            genre_counts[primary_genre] = genre_counts.get(primary_genre, 0) + 1

    # Relax artist cap only if hard filters left fewer unique artists than requested limit
    if len(chosen) < limit and deferred:
        for pos in deferred:
            if len(chosen) >= limit:
                break
            chosen.append(pos)

    return chosen


def recommend(
    catalogue: CatalogueIndex,
    track_ids: Iterable[str],
    adjustments: dict[str, float] | None = None,
    target_values: dict[str, float] | None = None,
    directions: dict[str, str] | None = None,
    feature_weights: dict[str, float] | None = None,
    preferred_tags: Iterable[str] | None = None,
    kept_tags: Iterable[str] | None = None,
    excluded_tags: Iterable[str] | None = None,
    discovery_level: str = "balanced",
    limit: int = 10,
    exclude_reference_tracks: bool = True,
    exclude_reference_artists: bool | None = None,
    exclude_explicit: bool = False,
    alpha: float = 0.75,
    beta: float = 0.25,
    liked_track_ids: Iterable[str] | None = None,
    disliked_track_ids: Iterable[str] | None = None,
    hidden_track_ids: Iterable[str] | None = None,
    external_tracks: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Score catalogue tracks against a user-steered target profile and return ranked results."""
    level = str(discovery_level).strip().lower()
    if level not in VALID_DISCOVERY_LEVELS:
        raise ValidationError(
            f"'discovery_level' must be one of {sorted(VALID_DISCOVERY_LEVELS)}, got '{discovery_level}'."
        )
    k = _validate_limit(limit)

    target_profile = build_target_profile(
        catalogue=catalogue,
        track_ids=track_ids,
        adjustments=adjustments,
        target_values=target_values,
        directions=directions,
        feature_weights=feature_weights,
        preferred_tags=preferred_tags,
        kept_tags=kept_tags,
        excluded_tags=excluded_tags,
        alpha=alpha,
        beta=beta,
        external_tracks=external_tracks,
    )

    n = catalogue.size
    eligible = np.ones(n, dtype=bool)

    if exclude_reference_tracks:
        for tid in target_profile.reference.track_ids:
            if catalogue.has_track(tid):
                eligible[catalogue.get_position(tid)] = False

    blocked_ids = _normalize_id_set(disliked_track_ids) | _normalize_id_set(hidden_track_ids)
    for tid in blocked_ids:
        if catalogue.has_track(tid):
            eligible[catalogue.get_position(tid)] = False

    # Exploratory defaults to excluding reference artists unless caller overrides explicitly
    hide_ref_artists = (level == "exploratory") if exclude_reference_artists is None else bool(exclude_reference_artists)
    if hide_ref_artists:
        ref_artists = target_profile.reference.reference_artists
        primary_artists_lower = catalogue.tracks_df["primary_artist"].str.strip().str.lower().to_numpy()
        eligible &= ~np.isin(primary_artists_lower, list(ref_artists))

    if exclude_explicit and "explicit" in catalogue.tracks_df.columns:
        explicit_flags = catalogue.tracks_df["explicit"].fillna(False).to_numpy(dtype=bool)
        eligible &= ~explicit_flags

    if target_profile.excluded_tags:
        excl = target_profile.excluded_tags
        tag_ok = np.array([tags.isdisjoint(excl) for tags in catalogue.genre_tags], dtype=bool)
        eligible &= tag_ok

    eligible_indices = np.flatnonzero(eligible)
    warnings: list[str] = []

    if len(eligible_indices) == 0:
        warnings.append(
            "No catalogue tracks matched all active filters. Try removing excluded tags or relaxing artist/explicit filters."
        )
        return _format_response(
            catalogue=catalogue,
            target_profile=target_profile,
            discovery_level=level,
            total_candidates=0,
            warnings=warnings,
            recommendations=[],
            feedback_applied=bool(blocked_ids or _normalize_id_set(liked_track_ids)),
            external_tracks=external_tracks,
        )

    # Core content-based scoring
    distances = compute_weighted_euclidean_distance(
        catalogue.scaled_matrix,
        target_profile.target_scaled,
        target_profile.weights_array,
    )
    numerical_sim = distance_to_similarity(distances)

    target_tag_weights = build_target_tag_weights(
        reference_tag_freqs=target_profile.reference.tag_frequencies,
        kept_tags=target_profile.kept_tags,
        preferred_tags=target_profile.preferred_tags,
    )
    tag_sim = compute_weighted_jaccard(catalogue.genre_tags, target_tag_weights)
    base_score = combine_similarity_scores(
        numerical_sim,
        tag_sim,
        alpha=target_profile.alpha,
        beta=target_profile.beta,
        has_target_tags=bool(target_tag_weights),
    )

    # Optional feedback influence from liked tracks (only applied when liked tracks exist)
    valid_liked = [
        tid for tid in _normalize_id_set(liked_track_ids)
        if catalogue.has_track(tid) and tid not in target_profile.reference.track_ids
    ]
    feedback_applied = bool(blocked_ids or valid_liked)
    if valid_liked:
        liked_pos = [catalogue.get_position(tid) for tid in valid_liked]
        liked_centroid = np.mean(catalogue.scaled_matrix[liked_pos], axis=0)
        liked_dist = compute_weighted_euclidean_distance(
            catalogue.scaled_matrix,
            liked_centroid,
            target_profile.weights_array,
        )
        liked_sim = distance_to_similarity(liked_dist)
        base_score = 0.94 * base_score + 0.06 * liked_sim

    # Discovery strategy adjustment (ranking strategy, never a fabricated audio feature)
    strategy_score = base_score.copy()
    if "popularity" in catalogue.tracks_df.columns:
        pop_norm = np.clip(
            catalogue.tracks_df["popularity"].fillna(50.0).to_numpy(dtype=np.float64) / 100.0,
            0.0,
            1.0,
        )
    else:
        pop_norm = np.full(n, 0.5, dtype=np.float64)

    if level == "familiar":
        strategy_score = strategy_score + 0.03 * pop_norm
        max_per_artist = 2
        genre_penalty = 0.005
    elif level == "balanced":
        max_per_artist = 1
        genre_penalty = 0.02
    else:  # exploratory
        # Only reward lower-popularity / unfamiliar-artist tracks within a musically relevant pool
        eligible_scores = base_score[eligible_indices]
        pool_floor = float(np.quantile(eligible_scores, 0.70)) if len(eligible_scores) > 20 else 0.0
        relevant_mask = base_score >= pool_floor
        strategy_score = np.where(relevant_mask, strategy_score + 0.06 * (1.0 - pop_norm), strategy_score)
        max_per_artist = 1
        genre_penalty = 0.04

    selected_positions = _greedy_diverse_select(
        candidate_indices=eligible_indices,
        strategy_scores=strategy_score,
        catalogue=catalogue,
        limit=k,
        max_per_artist=max_per_artist,
        genre_repeat_penalty=genre_penalty,
    )

    if len(selected_positions) < k:
        warnings.append(
            f"Only {len(selected_positions)} track(s) satisfied your constraints (requested {k}). "
            "Consider relaxing excluded tags or artist filters."
        )

    if target_profile.preferred_tags:
        pref_matched_any = any(
            not catalogue.genre_tags[pos].isdisjoint(target_profile.preferred_tags)
            for pos in selected_positions
        )
        if not pref_matched_any:
            warnings.append(
                "No top matches carried your preferred genre tags under the current numerical targets; "
                "results reflect the closest available numerical feature matches."
            )

    recommendations: list[dict[str, Any]] = []
    for rank_idx, pos in enumerate(selected_positions, start=1):
        tid = str(catalogue.tracks_df.iloc[pos]["track_id"])
        rec = catalogue.get_track_record(tid)

        cand_tags = catalogue.genre_tags[pos]
        pref_matches = sorted(cand_tags & target_profile.preferred_tags)
        ref_matches = sorted((cand_tags & set(target_profile.reference.tag_frequencies.keys())) - set(pref_matches))
        matching_tags = pref_matches + ref_matches

        explanation, breakdown = generate_explanation(
            catalogue=catalogue,
            candidate_pos=pos,
            target_profile=target_profile,
            matching_tags=matching_tags,
        )

        recommendations.append(
            {
                "rank": rank_idx,
                **rec,
                "match_score": round(float(base_score[pos]), 4),
                "numerical_similarity": round(float(numerical_sim[pos]), 4),
                "tag_similarity": round(float(tag_sim[pos]), 4),
                "matching_tags": matching_tags,
                "explanation": explanation,
                "feature_breakdown": breakdown,
            }
        )

    return _format_response(
        catalogue=catalogue,
        target_profile=target_profile,
        discovery_level=level,
        total_candidates=int(len(eligible_indices)),
        warnings=warnings,
        recommendations=recommendations,
        feedback_applied=feedback_applied,
        external_tracks=external_tracks,
    )


def _format_response(
    catalogue: CatalogueIndex,
    target_profile: Any,
    discovery_level: str,
    total_candidates: int,
    warnings: list[str],
    recommendations: list[dict[str, Any]],
    feedback_applied: bool,
    external_tracks: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    ext_map = external_tracks or {}
    ref_tracks = []
    for tid in target_profile.reference.track_ids:
        if catalogue.has_track(tid):
            rec = catalogue.get_track_record(tid)
            rec["source"] = "local"
            rec["has_audio_features"] = True
            ref_tracks.append(rec)
        elif tid in ext_map:
            ref_tracks.append(ext_map[tid])

    all_warnings = list(warnings)
    if target_profile.reference.baseline_note:
        all_warnings.insert(0, target_profile.reference.baseline_note)

    return {
        "reference_profile": {
            "track_ids": target_profile.reference.track_ids,
            "tracks": ref_tracks,
            "raw_mean": {k: round(v, 4) for k, v in target_profile.reference.raw_mean.items()},
            "tag_frequencies": {k: round(v, 4) for k, v in target_profile.reference.tag_frequencies.items()},
            "baseline_source": target_profile.reference.baseline_source,
            "baseline_note": target_profile.reference.baseline_note,
        },
        "target_profile": {
            "target_raw": {k: round(v, 4) for k, v in target_profile.target_raw.items()},
            "feature_weights": {k: round(v, 3) for k, v in target_profile.feature_weights.items()},
            "preferred_tags": sorted(target_profile.preferred_tags),
            "kept_tags": sorted(target_profile.kept_tags),
            "excluded_tags": sorted(target_profile.excluded_tags),
            "alpha": target_profile.alpha,
            "beta": target_profile.beta,
        },
        "discovery_level": discovery_level,
        "feedback_applied": feedback_applied,
        "total_candidates_after_filters": total_candidates,
        "warnings": all_warnings,
        "recommendations": recommendations,
    }
