"""Tests for MusicBrainz fallback lookup, SQLite caching, and external seed steering."""

from pathlib import Path
from unittest.mock import patch

import pytest

from backend.app import create_app
from backend.services.musicbrainz_service import search_musicbrainz_recordings

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


@pytest.fixture()
def client(tmp_path: Path):
    app = create_app(
        {
            "TESTING": True,
            "CATALOGUE_PATH": PROJECT_ROOT / "data" / "sample_tracks.csv",
            "FEATURE_METADATA_PATH": PROJECT_ROOT / "data" / "feature_metadata.json",
            "DATABASE_PATH": tmp_path / "mb_test.db",
        }
    )
    return app.test_client()


def _mock_mb_search_payload():
    return {
        "recordings": [
            {
                "id": "11111111-2222-3333-4444-555555555555",
                "title": "Obscure Niche Ballad",
                "length": 245000,
                "artist-credit": [{"name": "Unknown Indie Band", "joinphrase": ""}],
                "releases": [{"title": "Midnight Ep"}],
                "tags": [{"count": 3, "name": "alt-rock"}, {"count": 2, "name": "indie"}],
            },
            {
                # Duplicate title+artist live edition should be deduplicated
                "id": "99999999-2222-3333-4444-555555555555",
                "title": "Obscure Niche Ballad",
                "length": 250000,
                "artist-credit": [{"name": "Unknown Indie Band", "joinphrase": ""}],
                "releases": [{"title": "Live Session"}],
                "tags": [],
            },
        ]
    }


def test_musicbrainz_search_parses_and_deduplicates() -> None:
    with patch("backend.services.musicbrainz_service.requests.get") as mock_get:
        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = _mock_mb_search_payload()
        mock_get.return_value.raise_for_status = lambda: None

        results = search_musicbrainz_recordings("Obscure Niche Ballad", limit=5)

    assert len(results) == 1
    item = results[0]
    assert item["track_id"] == "mb:11111111-2222-3333-4444-555555555555"
    assert item["source"] == "musicbrainz"
    assert item["has_audio_features"] is False
    assert item["genre_tags"] == ["alt-rock", "indie"]
    assert item["album"] == "Midnight Ep"


def test_search_fallback_caches_and_supports_analyse_and_recommend(client) -> None:
    with patch("backend.routes.songs.search_musicbrainz_recordings") as mock_mb:
        mock_mb.return_value = [
            {
                "track_id": "mb:abc-123",
                "mbid": "abc-123",
                "source": "musicbrainz",
                "has_audio_features": False,
                "title": "Rare 2026 Track",
                "artists": "Niche Artist",
                "primary_artist": "Niche Artist",
                "album": "New Release",
                "genre_tags": ["alt-rock", "indie"],
                "popularity": None,
                "duration_ms": 220000,
                "explicit": False,
                "external_url": "https://musicbrainz.org/recording/abc-123",
                "features": {},
            }
        ]

        search_resp = client.get("/api/songs/search?q=rare+2026+track")
        assert search_resp.status_code == 200
        search_data = search_resp.get_json()
        assert search_data["count"] == 0
        assert search_data["external_count"] == 1
        assert search_data["external_results"][0]["track_id"] == "mb:abc-123"

    # Analyse resolves cached external seed and discloses estimated baseline
    analyse_resp = client.post("/api/analyse", json={"track_ids": ["mb:abc-123"]})
    assert analyse_resp.status_code == 200
    analysis = analyse_resp.get_json()
    assert analysis["tracks"][0]["has_audio_features"] is False
    assert analysis["aggregated_profile"]["baseline_source"] in {
        "estimated_from_external_tags",
        "catalogue_neutral_baseline",
    }
    assert analysis["aggregated_profile"]["baseline_note"]

    # Recommend returns valid ranked local matches with honest baseline disclosure warning
    rec_resp = client.post(
        "/api/recommend",
        json={
            "track_ids": ["mb:abc-123"],
            "adjustments": {"energy": 0.15},
            "limit": 5,
        },
    )
    assert rec_resp.status_code == 200
    rec_data = rec_resp.get_json()
    assert len(rec_data["recommendations"]) == 5
    assert any("External metadata seed" in w for w in rec_data["warnings"])
