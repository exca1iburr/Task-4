"""Transparent, value-grounded recommendation explanations."""

from __future__ import annotations

from typing import Any

import numpy as np

from backend.recommender.preprocessing import CatalogueIndex
from backend.recommender.profile_builder import TargetProfile


def _format_feature_value(value: float, unit: str) -> str:
    if unit == "BPM":
        return f"{value:.0f} BPM"
    if unit == "dB":
        return f"{value:.1f} dB"
    return f"{value:.2f}"


def generate_explanation(
    catalogue: CatalogueIndex,
    candidate_pos: int,
    target_profile: TargetProfile,
    matching_tags: list[str],
) -> tuple[str, list[dict[str, Any]]]:
    """Build a truthful explanation and per-feature breakdown from real computed deltas."""
    cand_raw = catalogue.raw_matrix[candidate_pos]
    cand_scaled = catalogue.scaled_matrix[candidate_pos]
    ref_raw = target_profile.reference.raw_mean
    target_raw = target_profile.target_raw

    breakdown: list[dict[str, Any]] = []
    shifted_hits: list[str] = []
    aligned_hits: list[str] = []
    tradeoff_notes: list[str] = []

    for idx, feat in enumerate(catalogue.feature_names):
        meta = catalogue.feature_metadata[feat]
        label = str(meta.get("label", feat.title()))
        unit = str(meta.get("unit", "value"))
        weight = float(target_profile.weights_array[idx])
        c_val = float(cand_raw[idx])
        r_val = float(ref_raw[feat])
        t_val = float(target_raw[feat])

        scaled_diff = float(cand_scaled[idx] - target_profile.target_scaled[idx])
        weighted_error = weight * (scaled_diff ** 2)

        span = max(1e-6, float(meta["max_bound"]) - float(meta["min_bound"]))
        requested_shift = t_val - r_val
        actual_shift_from_ref = c_val - r_val
        is_shifted_request = abs(requested_shift) > 0.03 * span
        within_native_tolerance = abs(c_val - t_val) <= 0.05 * span

        if weight <= 0.0:
            status = "ignored"
        elif (
            is_shifted_request
            and (requested_shift * actual_shift_from_ref > 0)
            and abs(actual_shift_from_ref) >= 0.02 * span
            and (abs(scaled_diff) <= 0.85 or abs(c_val - t_val) <= 0.10 * span)
        ):
            status = "shifted_as_requested"
        elif abs(scaled_diff) <= 0.65 or within_native_tolerance:
            status = "aligned"
        else:
            status = "tradeoff"

        breakdown.append(
            {
                "feature": feat,
                "label": label,
                "unit": unit,
                "candidate_value": round(c_val, 4),
                "reference_value": round(r_val, 4),
                "target_value": round(t_val, 4),
                "weight": round(weight, 3),
                "weighted_error": round(weighted_error, 4),
                "status": status,
            }
        )

    # Sort active features prioritizing user importance weight, then closeness to target
    active = [item for item in breakdown if item["weight"] > 0]
    by_importance_and_fit = sorted(active, key=lambda x: (-x["weight"], x["weighted_error"]))

    for item in by_importance_and_fit:
        if item["status"] == "shifted_as_requested" and len(shifted_hits) < 2:
            direction_word = "higher" if item["target_value"] > item["reference_value"] else "lower"
            shifted_hits.append(
                f"{direction_word} {item['label'].lower()} "
                f"({_format_feature_value(item['candidate_value'], item['unit'])} vs. "
                f"{_format_feature_value(item['reference_value'], item['unit'])} ref)"
            )
        elif item["status"] == "aligned" and len(aligned_hits) < 2:
            aligned_hits.append(
                f"{item['label'].lower()} ({_format_feature_value(item['candidate_value'], item['unit'])} "
                f"vs. target {_format_feature_value(item['target_value'], item['unit'])})"
            )

    by_error_desc = sorted(active, key=lambda x: -x["weighted_error"])
    if by_error_desc and by_error_desc[0]["status"] == "tradeoff":
        top_diff = by_error_desc[0]
        tradeoff_notes.append(
            f"differs most on {top_diff['label'].lower()} "
            f"({_format_feature_value(top_diff['candidate_value'], top_diff['unit'])} vs. "
            f"target {_format_feature_value(top_diff['target_value'], top_diff['unit'])})"
        )

    clauses: list[str] = []
    if shifted_hits:
        clauses.append(f"Matches your steered preference for {' and '.join(shifted_hits)}")
    if aligned_hits:
        prefix = "while staying close on" if clauses else "Closely aligns with your target"
        clauses.append(f"{prefix} {' and '.join(aligned_hits)}")
    if matching_tags:
        tag_str = ", ".join(matching_tags[:3])
        clauses.append(f"shares genre tags ({tag_str})")

    if not clauses:
        closest = sorted(active, key=lambda x: (x["weighted_error"], -x["weight"]))[0] if active else None
        if closest:
            clauses.append(
                f"Best available overall compromise, closest on {closest['label'].lower()} "
                f"({_format_feature_value(closest['candidate_value'], closest['unit'])})"
            )
        else:
            clauses.append("Matched based on combined feature similarity")

    summary = ", ".join(clauses) + "."
    if tradeoff_notes:
        summary += f" Trade-off: {tradeoff_notes[0]}."

    # Order breakdown by importance descending, then weighted error ascending
    breakdown.sort(key=lambda x: (-x["weight"], x["weighted_error"]))
    return summary, breakdown
