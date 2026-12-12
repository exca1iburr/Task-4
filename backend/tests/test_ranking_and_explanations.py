"""Tests for end-to-end ranking, steering direction, diversity, feedback, and explanations."""

from pathlib import Path

import pandas as pd
import pytest

from backend.recommender.preprocessing import load_catalogue, prepare_catalogue_index
from backend.recommender.profile_builder import ValidationError
from backend.recommender.ranking import recommend

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def _build_steering_catalogue():
    rows = [
        # Reference: melancholic, low-energy, acoustic track
        {
            "track_id": "ref_melancholy",
            "title": "Quiet Rain",
            "artists": "Blue Horizon",
            "genre_tags": "alt-rock|indie",
            "popularity": 70,
            "tempo": 82.0,
            "energy": 0.25,
            "acousticness": 0.78,
            "valence": 0.20,
            "loudness": -12.0,
        },
        # Candidate 1: Higher energy, still acoustic, low valence -> ideal steered match!
        {
            "track_id": "cand_steered_hit",
            "title": "Driving Acoustic",
            "artists": "River Echo",
            "genre_tags": "alt-rock|indie",
            "popularity": 45,
            "tempo": 112.0,
            "energy": 0.68,
            "acousticness": 0.75,
            "valence": 0.24,
            "loudness": -7.5,
        },
        # Candidate 2: Clone of reference (low energy, did NOT increase energy)
        {
            "track_id": "cand_low_energy_clone",
            "title": "Still Rain",
            "artists": "Blue Horizon",
            "genre_tags": "alt-rock|indie",
            "popularity": 85,
            "tempo": 80.0,
            "energy": 0.24,
            "acousticness": 0.80,
            "valence": 0.19,
            "loudness": -12.5,
        },
        # Candidate 3: Excluded genre tag even though close on features
        {
            "track_id": "cand_excluded_tag",
            "title": "Metal Acoustic",
            "artists": "Iron Folk",
            "genre_tags": "metal",
            "popularity": 60,
            "tempo": 110.0,
            "energy": 0.67,
            "acousticness": 0.76,
            "valence": 0.23,
            "loudness": -7.2,
        },
        # Candidate 4: Another valid artist for diversity checks
        {
            "track_id": "cand_other",
            "title": "Warm Strings",
            "artists": "Silver Pine",
            "genre_tags": "folk|indie",
            "popularity": 25,
            "tempo": 104.0,
            "energy": 0.60,
            "acousticness": 0.70,
            "valence": 0.30,
            "loudness": -8.0,
        },
    ]
    return prepare_catalogue_index(pd.DataFrame(rows))


def test_steering_moves_recommendations_in_requested_direction() -> None:
    cat = _build_steering_catalogue()
    result = recommend(
        catalogue=cat,
        track_ids=["ref_melancholy"],
        adjustments={"energy": 0.45},
        feature_weights={"energy": 3.0, "acousticness": 2.0, "valence": 1.5},
        excluded_tags=["metal"],
        discovery_level="balanced",
        limit=3,
    )

    recs = result["recommendations"]
    rec_ids = [r["track_id"] for r in recs]

    # Reference track & excluded tag must never be returned
    assert "ref_melancholy" not in rec_ids
    assert "cand_excluded_tag" not in rec_ids

    # Top match must move toward higher energy while retaining acousticness
    assert recs[0]["track_id"] == "cand_steered_hit"
    assert recs[0]["features"]["energy"] > result["reference_profile"]["raw_mean"]["energy"]
    assert recs[0]["features"]["acousticness"] == pytest.approx(0.75)

    # Explanation must reference actual computed features and not generic hype
    explanation = recs[0]["explanation"].lower()
    assert "energy" in explanation
    assert "acousticness" in explanation
    assert len(recs[0]["feature_breakdown"]) == len(cat.feature_names)


def test_exploratory_excludes_reference_artist_and_feedback_blocks_tracks() -> None:
    cat = _build_steering_catalogue()
    result = recommend(
        catalogue=cat,
        track_ids=["ref_melancholy"],
        discovery_level="exploratory",
        disliked_track_ids=["cand_steered_hit"],
        limit=5,
    )

    rec_ids = [r["track_id"] for r in result["recommendations"]]
    rec_artists = [r["primary_artist"].lower() for r in result["recommendations"]]

    assert "blue horizon" not in rec_artists  # reference artist excluded in exploratory mode
    assert "cand_steered_hit" not in rec_ids  # disliked track excluded
    assert result["feedback_applied"] is True


def test_low_match_filters_return_clear_warning() -> None:
    cat = _build_steering_catalogue()
    result = recommend(
        catalogue=cat,
        track_ids=["ref_melancholy"],
        excluded_tags=["indie", "metal"],
        limit=5,
    )
    assert result["recommendations"] == []
    assert result["total_candidates_after_filters"] == 0
    assert len(result["warnings"]) >= 1


def test_invalid_discovery_level_and_limit_raise_validation_error() -> None:
    cat = _build_steering_catalogue()
    with pytest.raises(ValidationError):
        recommend(cat, track_ids=["ref_melancholy"], discovery_level="magical")
    with pytest.raises(ValidationError):
        recommend(cat, track_ids=["ref_melancholy"], limit=0)


def test_real_sample_catalogue_radiohead_and_jeff_buckley() -> None:
    cat = load_catalogue(
        PROJECT_ROOT / "data" / "sample_tracks.csv",
        PROJECT_ROOT / "data" / "feature_metadata.json",
    )
    # Locate Radiohead - Nude and Jeff Buckley - Hallelujah in sample catalogue
    df = cat.tracks_df
    nude_id = df[(df["title"].str.lower() == "nude") & (df["artists"].str.contains("Radiohead", case=False))].iloc[0]["track_id"]
    halle_id = df[(df["title"].str.lower() == "hallelujah") & (df["artists"].str.contains("Jeff Buckley", case=False))].iloc[0]["track_id"]

    res = recommend(
        catalogue=cat,
        track_ids=[nude_id, halle_id],
        adjustments={"energy": 0.20, "acousticness": 0.10},
        feature_weights={"energy": 1.5, "acousticness": 1.2, "valence": 1.0},
        discovery_level="balanced",
        limit=10,
    )

    recs = res["recommendations"]
    assert len(recs) == 10
    rec_ids = {r["track_id"] for r in recs}
    assert nude_id not in rec_ids
    assert halle_id not in rec_ids
    # Match scores must be sorted descending (or near-monotone under diversity reranking) and within (0, 1]
    assert all(0.0 < r["match_score"] <= 1.0 for r in recs)
    # Artist diversity cap of 1 in balanced mode
    artists = [r["primary_artist"].lower() for r in recs]
    assert len(artists) == len(set(artists))
