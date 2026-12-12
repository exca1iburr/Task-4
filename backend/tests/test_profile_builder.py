"""Tests for reference profile aggregation and target profile validation."""

import math

import numpy as np
import pandas as pd
import pytest

from backend.recommender.preprocessing import prepare_catalogue_index
from backend.recommender.profile_builder import (
    ValidationError,
    build_reference_profile,
    build_target_profile,
)


def _sample_catalogue():
    df = pd.DataFrame(
        [
            {
                "track_id": "r1",
                "title": "Ref One",
                "artists": "Artist A",
                "genre_tags": "alt-rock|melancholy",
                "tempo": 90.0,
                "energy": 0.30,
                "acousticness": 0.80,
                "valence": 0.20,
            },
            {
                "track_id": "r2",
                "title": "Ref Two",
                "artists": "Artist B",
                "genre_tags": "alt-rock|folk",
                "tempo": 110.0,
                "energy": 0.50,
                "acousticness": 0.60,
                "valence": 0.40,
            },
            {
                "track_id": "c1",
                "title": "Cand One",
                "artists": "Artist C",
                "genre_tags": "indie",
                "tempo": 120.0,
                "energy": 0.75,
                "acousticness": 0.40,
                "valence": 0.60,
            },
        ]
    )
    return prepare_catalogue_index(df)


def test_reference_profile_aggregates_mean_and_tag_frequencies() -> None:
    cat = _sample_catalogue()
    # Passing duplicate r1 should not double-count r1
    ref = build_reference_profile(cat, ["r1", "r1", "r2"])

    assert ref.track_ids == ["r1", "r2"]
    assert ref.raw_mean["energy"] == pytest.approx(0.40)
    assert ref.raw_mean["acousticness"] == pytest.approx(0.70)
    assert ref.tag_frequencies == {"alt-rock": 1.0, "folk": 0.5, "melancholy": 0.5}

    # Affine scaler consistency: scaled mean == scale(raw_mean)
    raw_vec = np.array([ref.raw_mean[f] for f in cat.feature_names])
    assert np.allclose(ref.scaled_mean, cat.scale_raw_vector(raw_vec))


def test_target_profile_adjustments_clamping_and_weights() -> None:
    cat = _sample_catalogue()
    target = build_target_profile(
        cat,
        track_ids=["r1"],
        adjustments={"energy": 0.25, "acousticness": 0.50},  # 0.80 + 0.50 -> clamped to 1.0
        feature_weights={"energy": 2.0, "acousticness": 1.5, "valence": 0.0},
        preferred_tags=["indie"],
        excluded_tags=["metal"],
    )

    assert target.target_raw["energy"] == pytest.approx(0.55)
    assert target.target_raw["acousticness"] == pytest.approx(1.0)
    assert target.feature_weights["energy"] == pytest.approx(2.0)
    assert target.feature_weights["valence"] == pytest.approx(0.0)
    assert "indie" in target.preferred_tags
    assert "metal" in target.excluded_tags


def test_target_profile_directions_mode() -> None:
    cat = _sample_catalogue()
    target = build_target_profile(
        cat,
        track_ids=["r1"],
        directions={"energy": "more", "valence": "less", "tempo": "similar"},
    )
    assert target.target_raw["energy"] > target.reference.raw_mean["energy"]
    assert target.target_raw["valence"] < target.reference.raw_mean["valence"]
    assert target.target_raw["tempo"] == pytest.approx(target.reference.raw_mean["tempo"])


@pytest.mark.parametrize(
    "kwargs",
    [
        {"track_ids": []},
        {"track_ids": ["nonexistent_id"]},
        {"track_ids": ["r1"], "adjustments": {"unknown_feature": 0.1}},
        {"track_ids": ["r1"], "adjustments": {"energy": 5.0}},  # exceeds span 1.0
        {"track_ids": ["r1"], "adjustments": {"energy": math.nan}},
        {"track_ids": ["r1"], "target_values": {"energy": 1.5}},  # out of [0, 1]
        {"track_ids": ["r1"], "directions": {"energy": "way_higher"}},
        {"track_ids": ["r1"], "adjustments": {"energy": 0.1}, "target_values": {"energy": 0.5}},
        {"track_ids": ["r1"], "feature_weights": {"energy": -1.0}},
        {
            "track_ids": ["r1"],
            "feature_weights": {"tempo": 0.0, "energy": 0.0, "acousticness": 0.0, "valence": 0.0},
        },
        {"track_ids": ["r1"], "preferred_tags": ["indie"], "excluded_tags": ["indie"]},
    ],
)
def test_target_profile_rejects_invalid_inputs(kwargs: dict) -> None:
    cat = _sample_catalogue()
    with pytest.raises(ValidationError):
        build_target_profile(cat, **kwargs)
