"""Tests for catalogue preprocessing, missing value handling, and scaling."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from backend.recommender.preprocessing import (
    load_catalogue,
    parse_genre_tags,
    prepare_catalogue_index,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


def test_parse_genre_tags_handles_formats() -> None:
    assert parse_genre_tags("alt-rock|indie|Rock") == frozenset({"alt-rock", "indie", "rock"})
    assert parse_genre_tags("jazz, soul") == frozenset({"jazz", "soul"})
    assert parse_genre_tags(None) == frozenset()
    assert parse_genre_tags("") == frozenset()


def test_prepare_catalogue_handles_missing_values_and_duplicates() -> None:
    df = pd.DataFrame(
        [
            {
                "track_id": "t1",
                "title": "Song A",
                "artists": "Artist 1",
                "genre_tags": "indie|rock",
                "tempo": 100.0,
                "energy": 0.4,
                "valence": 0.3,
            },
            {
                "track_id": "t1",  # duplicate track_id
                "title": "Song A",
                "artists": "Artist 1",
                "genre_tags": "indie|rock",
                "tempo": 100.0,
                "energy": 0.4,
                "valence": 0.3,
            },
            {
                "track_id": "t2",
                "title": "Song B",
                "artists": "Artist 2",
                "genre_tags": "",
                "tempo": np.nan,  # missing numerical feature
                "energy": 0.8,
                "valence": 0.7,
            },
            {
                "track_id": "t3",
                "title": "Song C",
                "artists": "Artist 3",
                "genre_tags": "ambient",
                "tempo": np.nan,
                "energy": np.nan,
                "valence": np.nan,  # all numerical missing -> should be dropped
            },
        ]
    )

    catalogue = prepare_catalogue_index(df)
    assert catalogue.size == 2
    assert catalogue.feature_names == ["tempo", "energy", "valence"]
    assert not catalogue.has_track("t3")

    # Missing tempo on t2 should be reported as None in record (not fabricated), while scaled matrix is finite
    rec_t2 = catalogue.get_track_record("t2")
    assert rec_t2["features"]["tempo"] is None
    assert rec_t2["features"]["energy"] == pytest.approx(0.8)
    assert np.isfinite(catalogue.scaled_matrix).all()

    # Scaling a raw vector uses the same fitted scaler as the catalogue
    t1_pos = catalogue.get_position("t1")
    re_scaled = catalogue.scale_raw_vector(catalogue.raw_matrix[t1_pos])
    assert np.allclose(re_scaled, catalogue.scaled_matrix[t1_pos])


def test_load_sample_catalogue_end_to_end() -> None:
    sample_path = PROJECT_ROOT / "data" / "sample_tracks.csv"
    metadata_path = PROJECT_ROOT / "data" / "feature_metadata.json"
    catalogue = load_catalogue(sample_path, metadata_path)

    assert catalogue.size == 600
    assert "energy" in catalogue.feature_names
    assert "tempo" in catalogue.feature_names
    assert len(catalogue.all_genres) > 20
