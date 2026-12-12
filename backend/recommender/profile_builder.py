"""Reference and target preference profile construction with strict validation."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Iterable

import numpy as np

from backend.recommender.preprocessing import CatalogueIndex


class ValidationError(ValueError):
    """Raised when user inputs (track IDs, feature adjustments, weights, tags) are invalid."""


VALID_DIRECTIONS = frozenset({"less", "similar", "more"})


@dataclass
class ReferenceProfile:
    """Aggregated profile built from one or more user-selected reference songs."""

    track_ids: list[str]
    reference_artists: frozenset[str]
    raw_mean: dict[str, float]
    scaled_mean: np.ndarray
    tag_frequencies: dict[str, float]
    external_track_ids: list[str] = field(default_factory=list)
    baseline_source: str = "measured_local"
    baseline_note: str | None = None


@dataclass
class TargetProfile:
    """User-steered target profile separating target values from feature importance weights."""

    reference: ReferenceProfile
    target_raw: dict[str, float]
    target_scaled: np.ndarray
    feature_weights: dict[str, float]
    weights_array: np.ndarray
    preferred_tags: frozenset[str]
    kept_tags: frozenset[str]
    excluded_tags: frozenset[str]
    alpha: float
    beta: float


def _deduplicate_preserving_order(items: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for item in items:
        cleaned = str(item).strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            ordered.append(cleaned)
    return ordered


def _validate_finite_float(value: object, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"'{field_name}' must be a numeric value, got {type(value).__name__}.")
    num = float(value)
    if not math.isfinite(num):
        raise ValidationError(f"'{field_name}' must be finite, got {value}.")
    return num


def _map_external_tags_to_catalogue(
    ext_tags: Iterable[str],
    catalogue_genres: list[str],
) -> set[str]:
    """Map external metadata tags (e.g. 'progressive rock') to overlapping catalogue tags."""
    cat_set = set(catalogue_genres)
    matched: set[str] = set()
    for raw_tag in ext_tags:
        norm = str(raw_tag).strip().lower()
        if not norm:
            continue
        if norm in cat_set:
            matched.add(norm)
            continue
        hyphenated = norm.replace(" ", "-")
        if hyphenated in cat_set:
            matched.add(hyphenated)
            continue
        tokens = [tok for tok in norm.replace("-", " ").split() if len(tok) >= 3]
        for cat_tag in catalogue_genres:
            cat_words = set(cat_tag.replace("-", " ").split())
            if any(tok in cat_words for tok in tokens):
                matched.add(cat_tag)
    return matched


def _estimate_baseline_from_external(
    catalogue: CatalogueIndex,
    external_records: list[dict[str, Any]],
) -> tuple[np.ndarray, np.ndarray, str, str]:
    """Estimate a starting numerical baseline from same-artist or tag-matched local tracks."""
    ext_artists = {
        str(rec.get("primary_artist", "")).strip().lower()
        for rec in external_records
        if str(rec.get("primary_artist", "")).strip()
    }
    ext_tags_raw = [
        str(tag).strip().lower()
        for rec in external_records
        for tag in (rec.get("genre_tags") or [])
        if str(tag).strip()
    ]
    mapped_cat_tags = _map_external_tags_to_catalogue(ext_tags_raw, catalogue.all_genres)

    artist_positions: list[int] = []
    if ext_artists:
        primary_col = catalogue.tracks_df["primary_artist"].str.strip().str.lower()
        artist_positions = [int(i) for i in np.flatnonzero(primary_col.isin(ext_artists))]

    tag_scored: list[tuple[int, int]] = []
    if mapped_cat_tags:
        for pos, c_tags in enumerate(catalogue.genre_tags):
            overlap = len(c_tags & mapped_cat_tags)
            if overlap > 0:
                tag_scored.append((overlap, pos))
        tag_scored.sort(key=lambda item: -item[0])

    chosen_positions: list[int] = []
    if artist_positions:
        chosen_positions.extend(artist_positions[:30])
    for _, pos in tag_scored:
        if pos not in chosen_positions:
            chosen_positions.append(pos)
        if len(chosen_positions) >= 50:
            break

    if chosen_positions:
        raw_mean_vec = np.mean(catalogue.raw_matrix[chosen_positions], axis=0)
        scaled_mean_vec = np.mean(catalogue.scaled_matrix[chosen_positions], axis=0)
        basis = (
            "same-artist and matching-tag catalogue tracks"
            if artist_positions and mapped_cat_tags
            else "same-artist catalogue tracks"
            if artist_positions
            else "matching-genre catalogue tracks"
        )
        note = (
            f"External metadata seed(s) do not include measured audio features. "
            f"Starting numerical sliders were estimated from {len(chosen_positions)} {basis} "
            f"so you can steer from a sensible baseline."
        )
        return raw_mean_vec, scaled_mean_vec, "estimated_from_external_tags", note

    raw_mean_vec = np.mean(catalogue.raw_matrix, axis=0)
    scaled_mean_vec = np.mean(catalogue.scaled_matrix, axis=0)
    note = (
        "External metadata seed(s) lack measured audio features and matched no catalogue tags. "
        "Starting from neutral catalogue averages so you can steer manually."
    )
    return raw_mean_vec, scaled_mean_vec, "catalogue_neutral_baseline", note


def build_reference_profile(
    catalogue: CatalogueIndex,
    track_ids: Iterable[str],
    external_tracks: dict[str, dict[str, Any]] | None = None,
) -> ReferenceProfile:
    """Build the mean normalized feature vector and tag frequencies for local and/or external seeds."""
    clean_ids = _deduplicate_preserving_order(track_ids)
    if not clean_ids:
        raise ValidationError("At least one valid reference track_id is required.")

    ext_map = external_tracks or {}
    local_ids = [tid for tid in clean_ids if catalogue.has_track(tid)]
    external_ids = [tid for tid in clean_ids if not catalogue.has_track(tid) and tid in ext_map]
    unknown_ids = [tid for tid in clean_ids if tid not in local_ids and tid not in external_ids]

    if unknown_ids:
        raise ValidationError(f"Unknown reference track_id(s): {unknown_ids}")

    if local_ids:
        positions = [catalogue.get_position(tid) for tid in local_ids]
        raw_mean_vec = np.mean(catalogue.raw_matrix[positions], axis=0)
        scaled_mean_vec = np.mean(catalogue.scaled_matrix[positions], axis=0)
        if external_ids:
            baseline_source = "measured_local_and_external_tags"
            baseline_note = (
                "Numerical baseline uses measured features from your local seed track(s); "
                "external MusicBrainz seed(s) contribute genre/style tags and artist context only."
            )
        else:
            baseline_source = "measured_local"
            baseline_note = None
    else:
        ext_records = [ext_map[tid] for tid in external_ids]
        raw_mean_vec, scaled_mean_vec, baseline_source, baseline_note = _estimate_baseline_from_external(
            catalogue, ext_records
        )

    raw_mean = {
        feat: float(raw_mean_vec[idx])
        for idx, feat in enumerate(catalogue.feature_names)
    }

    tag_counts: dict[str, int] = {}
    artists: set[str] = set()
    n_refs = len(clean_ids)

    for tid in local_ids:
        pos = catalogue.get_position(tid)
        primary_artist = str(catalogue.tracks_df.iloc[pos]["primary_artist"]).strip().lower()
        if primary_artist:
            artists.add(primary_artist)
        for tag in catalogue.genre_tags[pos]:
            tag_counts[tag] = tag_counts.get(tag, 0) + 1

    for tid in external_ids:
        rec = ext_map[tid]
        primary_artist = str(rec.get("primary_artist", "")).strip().lower()
        if primary_artist:
            artists.add(primary_artist)
        raw_ext_tags = [str(t).strip().lower() for t in (rec.get("genre_tags") or []) if str(t).strip()]
        mapped_tags = _map_external_tags_to_catalogue(raw_ext_tags, catalogue.all_genres)
        for tag in set(raw_ext_tags) | mapped_tags:
            tag_counts[tag] = tag_counts.get(tag, 0) + 1

    tag_frequencies = {
        tag: count / n_refs
        for tag, count in sorted(tag_counts.items())
    }

    return ReferenceProfile(
        track_ids=clean_ids,
        reference_artists=frozenset(artists),
        raw_mean=raw_mean,
        scaled_mean=scaled_mean_vec,
        tag_frequencies=tag_frequencies,
        external_track_ids=external_ids,
        baseline_source=baseline_source,
        baseline_note=baseline_note,
    )


def _normalize_tag_collection(tags: Iterable[str] | None) -> frozenset[str]:
    if tags is None:
        return frozenset()
    if isinstance(tags, str):
        raise ValidationError("Tag collections must be lists/sets of strings, not a single string.")
    return frozenset(str(t).strip().lower() for t in tags if str(t).strip())


def build_target_profile(
    catalogue: CatalogueIndex,
    track_ids: Iterable[str],
    adjustments: dict[str, float] | None = None,
    target_values: dict[str, float] | None = None,
    directions: dict[str, str] | None = None,
    feature_weights: dict[str, float] | None = None,
    preferred_tags: Iterable[str] | None = None,
    kept_tags: Iterable[str] | None = None,
    excluded_tags: Iterable[str] | None = None,
    alpha: float = 0.75,
    beta: float = 0.25,
    external_tracks: dict[str, dict[str, Any]] | None = None,
) -> TargetProfile:
    """Apply validated target adjustments, importance weights, and tag controls."""
    reference = build_reference_profile(catalogue, track_ids, external_tracks=external_tracks)
    valid_features = set(catalogue.feature_names)

    alpha_val = _validate_finite_float(alpha, "alpha")
    beta_val = _validate_finite_float(beta, "beta")
    if alpha_val < 0 or beta_val < 0 or (alpha_val + beta_val) <= 0:
        raise ValidationError("alpha and beta must be non-negative with alpha + beta > 0.")

    adj_map = adjustments or {}
    val_map = target_values or {}
    dir_map = directions or {}
    weight_map = feature_weights or {}

    for param_name, mapping in (
        ("adjustments", adj_map),
        ("target_values", val_map),
        ("directions", dir_map),
        ("feature_weights", weight_map),
    ):
        if not isinstance(mapping, dict):
            raise ValidationError(f"'{param_name}' must be a mapping keyed by feature name.")
        unknown_feats = set(mapping.keys()) - valid_features
        if unknown_feats:
            raise ValidationError(
                f"Unknown feature name(s) in '{param_name}': {sorted(unknown_feats)}. "
                f"Supported features: {catalogue.feature_names}"
            )

    overlapping_targets = (set(adj_map.keys()) & set(val_map.keys())) | (
        set(adj_map.keys()) & set(dir_map.keys())
    ) | (set(val_map.keys()) & set(dir_map.keys()))
    if overlapping_targets:
        raise ValidationError(
            f"Specify at most one target mode (adjustments, target_values, or directions) per feature: "
            f"{sorted(overlapping_targets)}"
        )

    target_raw: dict[str, float] = {}
    target_raw_vec = np.zeros(len(catalogue.feature_names), dtype=np.float64)

    for idx, feat in enumerate(catalogue.feature_names):
        meta = catalogue.feature_metadata[feat]
        min_b = float(meta["min_bound"])
        max_b = float(meta["max_bound"])
        span = max_b - min_b
        ref_val = reference.raw_mean[feat]

        if feat in val_map:
            desired = _validate_finite_float(val_map[feat], f"target_values.{feat}")
            if desired < min_b or desired > max_b:
                raise ValidationError(
                    f"target_values['{feat}']={desired} is outside valid bounds [{min_b}, {max_b}]."
                )
        elif feat in adj_map:
            delta = _validate_finite_float(adj_map[feat], f"adjustments.{feat}")
            if abs(delta) > span:
                raise ValidationError(
                    f"adjustments['{feat}']={delta} exceeds maximum feature span {span} ([{min_b}, {max_b}])."
                )
            desired = float(np.clip(ref_val + delta, min_b, max_b))
        elif feat in dir_map:
            direction = str(dir_map[feat]).strip().lower()
            if direction not in VALID_DIRECTIONS:
                raise ValidationError(
                    f"directions['{feat}'] must be one of {sorted(VALID_DIRECTIONS)}, got '{dir_map[feat]}'."
                )
            # Shift by 0.75 standard deviations (bounded to valid feature range)
            std = float(meta.get("observed_std", span * 0.15))
            shift = 0.75 * std
            if direction == "more":
                desired = float(np.clip(ref_val + shift, min_b, max_b))
            elif direction == "less":
                desired = float(np.clip(ref_val - shift, min_b, max_b))
            else:
                desired = ref_val
        else:
            desired = ref_val

        target_raw[feat] = desired
        target_raw_vec[idx] = desired

    target_scaled = catalogue.scale_raw_vector(target_raw_vec)

    resolved_weights: dict[str, float] = {}
    weights_arr = np.zeros(len(catalogue.feature_names), dtype=np.float64)
    for idx, feat in enumerate(catalogue.feature_names):
        w = _validate_finite_float(weight_map.get(feat, 1.0), f"feature_weights.{feat}")
        if w < 0.0 or w > 10.0:
            raise ValidationError(f"feature_weights['{feat}'] must be between 0.0 and 10.0, got {w}.")
        resolved_weights[feat] = w
        weights_arr[idx] = w

    if float(np.sum(weights_arr)) <= 0.0:
        raise ValidationError("At least one feature weight must be strictly positive (> 0).")

    pref = _normalize_tag_collection(preferred_tags)
    kept = _normalize_tag_collection(kept_tags)
    excl = _normalize_tag_collection(excluded_tags)

    conflict_tags = (pref | kept) & excl
    if conflict_tags:
        raise ValidationError(
            f"Tag(s) cannot be both preferred/kept and excluded: {sorted(conflict_tags)}"
        )

    return TargetProfile(
        reference=reference,
        target_raw=target_raw,
        target_scaled=target_scaled,
        feature_weights=resolved_weights,
        weights_array=weights_arr,
        preferred_tags=pref,
        kept_tags=kept,
        excluded_tags=excl,
        alpha=alpha_val,
        beta=beta_val,
    )
