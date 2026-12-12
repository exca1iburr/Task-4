"""Tests for weighted distance and tag similarity calculations."""

import numpy as np
import pytest

from backend.recommender.similarity import (
    build_target_tag_weights,
    combine_similarity_scores,
    compute_weighted_euclidean_distance,
    compute_weighted_jaccard,
    distance_to_similarity,
)


def test_weighted_euclidean_distance_and_similarity() -> None:
    candidates = np.array(
        [
            [0.0, 0.0],  # exact match to target
            [1.0, 0.0],  # differs on dim 0
            [0.0, 1.0],  # differs on dim 1
        ]
    )
    target = np.array([0.0, 0.0])
    weights = np.array([3.0, 1.0])

    distances = compute_weighted_euclidean_distance(candidates, target, weights)
    # dim 0 has weight 3/4 -> sqrt(0.75); dim 1 has weight 1/4 -> sqrt(0.25) = 0.5
    assert distances[0] == pytest.approx(0.0)
    assert distances[1] == pytest.approx(np.sqrt(0.75))
    assert distances[2] == pytest.approx(0.5)

    sims = distance_to_similarity(distances)
    assert sims[0] == pytest.approx(1.0)
    assert sims[2] > sims[1]


def test_weighted_jaccard_matches_standard_jaccard_and_handles_empty() -> None:
    target_weights = build_target_tag_weights(
        reference_tag_freqs={"rock": 1.0, "indie": 1.0},
        kept_tags=frozenset(),
        preferred_tags=frozenset(),
    )
    cand_tags = [
        frozenset({"rock", "indie"}),  # 2/2 = 1.0
        frozenset({"rock", "jazz"}),   # 1/3
        frozenset(),                   # 0.0
    ]
    scores = compute_weighted_jaccard(cand_tags, target_weights)
    assert scores[0] == pytest.approx(1.0)
    assert scores[1] == pytest.approx(1.0 / 3.0)
    assert scores[2] == pytest.approx(0.0)

    empty_scores = compute_weighted_jaccard(cand_tags, {})
    assert np.all(empty_scores == 0.0)


def test_combine_similarity_scores() -> None:
    num_sim = np.array([0.8, 0.5])
    tag_sim = np.array([0.4, 1.0])

    combined = combine_similarity_scores(num_sim, tag_sim, alpha=0.75, beta=0.25, has_target_tags=True)
    assert combined[0] == pytest.approx(0.75 * 0.8 + 0.25 * 0.4)
    assert combined[1] == pytest.approx(0.75 * 0.5 + 0.25 * 1.0)

    # When no target tags exist, falls back cleanly to numerical similarity
    no_tag_combined = combine_similarity_scores(num_sim, np.zeros(2), alpha=0.75, beta=0.25, has_target_tags=False)
    assert np.allclose(no_tag_combined, num_sim)
