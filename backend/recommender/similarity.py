"""Weighted numerical and categorical similarity functions for TuneMatch."""

from __future__ import annotations

import numpy as np


def compute_weighted_euclidean_distance(
    candidate_scaled: np.ndarray,
    target_scaled: np.ndarray,
    weights: np.ndarray,
) -> np.ndarray:
    """Compute sqrt(sum(w_i * (x_i - t_i)^2) / sum(w_i)) across candidate rows."""
    weight_sum = float(np.sum(weights))
    if weight_sum <= 0.0:
        raise ValueError("Sum of feature weights must be strictly positive.")

    diff = candidate_scaled - target_scaled.reshape(1, -1)
    weighted_sq = (diff ** 2) * weights.reshape(1, -1)
    return np.sqrt(np.sum(weighted_sq, axis=1) / weight_sum)


def distance_to_similarity(distances: np.ndarray) -> np.ndarray:
    """Convert non-negative distances into relative (0, 1] similarity scores."""
    return 1.0 / (1.0 + np.maximum(0.0, distances))


def build_target_tag_weights(
    reference_tag_freqs: dict[str, float],
    kept_tags: frozenset[str],
    preferred_tags: frozenset[str],
) -> dict[str, float]:
    """Combine passive reference tag frequencies with explicit kept/preferred tag weights."""
    weights: dict[str, float] = {}
    for tag, freq in reference_tag_freqs.items():
        if freq > 0:
            weights[tag] = float(freq)
    for tag in kept_tags:
        weights[tag] = max(weights.get(tag, 0.0), 1.0)
    for tag in preferred_tags:
        weights[tag] = max(weights.get(tag, 0.0), 1.5)
    return weights


def compute_weighted_jaccard(
    candidate_tags_list: list[frozenset[str]],
    target_tag_weights: dict[str, float],
) -> np.ndarray:
    """Compute weighted Jaccard similarity between candidate tag sets and weighted target tags.

    Reduces to exact Jaccard |A & B| / |A | B| when all target tag weights equal 1.0.
    """
    n = len(candidate_tags_list)
    scores = np.zeros(n, dtype=np.float64)
    if not target_tag_weights:
        return scores

    target_total = float(sum(target_tag_weights.values()))
    for idx, c_tags in enumerate(candidate_tags_list):
        if not c_tags:
            continue
        intersection = 0.0
        extra_candidate = 0.0
        for tag in c_tags:
            w = target_tag_weights.get(tag)
            if w is not None:
                intersection += w
            else:
                extra_candidate += 1.0
        union = target_total + extra_candidate
        if union > 0.0:
            scores[idx] = intersection / union
    return scores


def combine_similarity_scores(
    numerical_similarity: np.ndarray,
    tag_similarity: np.ndarray,
    alpha: float,
    beta: float,
    has_target_tags: bool = True,
) -> np.ndarray:
    """Combine normalized numerical and categorical similarity scores."""
    effective_beta = beta if has_target_tags else 0.0
    total_weight = alpha + effective_beta
    if total_weight <= 0.0:
        return numerical_similarity.copy()
    return (alpha * numerical_similarity + effective_beta * tag_similarity) / total_weight
