"""Integration tests for TuneMatch Flask API endpoints."""

from pathlib import Path

import pytest

from backend.app import create_app

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


@pytest.fixture()
def client(tmp_path: Path):
    app = create_app(
        {
            "TESTING": True,
            "CATALOGUE_PATH": PROJECT_ROOT / "data" / "sample_tracks.csv",
            "FEATURE_METADATA_PATH": PROJECT_ROOT / "data" / "feature_metadata.json",
            "DATABASE_PATH": tmp_path / "api_test.db",
        }
    )
    return app.test_client()


def test_health_and_catalogue_info(client) -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["status"] == "ok"
    assert body["catalogue_tracks"] == 600

    info_resp = client.get("/api/catalogue/info")
    assert info_resp.status_code == 200
    info = info_resp.get_json()
    assert "energy" in info["feature_names"]
    assert "mood_tags" in info["missing_from_dataset"]
    assert info["total_genres"] > 20


def test_song_search_found_ambiguous_and_not_found(client) -> None:
    # Multi-token search
    resp = client.get("/api/songs/search?q=radiohead+nude")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["count"] >= 1
    assert any(r["title"].lower() == "nude" for r in data["results"])

    # Empty query rejected
    bad_resp = client.get("/api/songs/search?q=")
    assert bad_resp.status_code == 400

    # Nonexistent query returns clear empty message
    none_resp = client.get("/api/songs/search?q=xyznonexistentsong999")
    assert none_resp.status_code == 200
    none_data = none_resp.get_json()
    assert none_data["count"] == 0
    assert "message" in none_data


def test_analyse_and_recommend_flow(client) -> None:
    search_resp = client.get("/api/songs/search?q=radiohead")
    radiohead_tracks = search_resp.get_json()["results"]
    nude = next(t for t in radiohead_tracks if t["title"].lower() == "nude")

    jeff_resp = client.get("/api/songs/search?q=jeff+buckley")
    halle = jeff_resp.get_json()["results"][0]

    analyse_resp = client.post(
        "/api/analyse",
        json={"track_ids": [nude["track_id"], halle["track_id"]]},
    )
    assert analyse_resp.status_code == 200
    analysis = analyse_resp.get_json()
    assert len(analysis["tracks"]) == 2
    assert "energy" in analysis["aggregated_profile"]["raw_mean"]

    rec_resp = client.post(
        "/api/recommend",
        json={
            "track_ids": [nude["track_id"], halle["track_id"]],
            "adjustments": {"energy": 0.25, "acousticness": 0.05},
            "feature_weights": {"energy": 1.5, "acousticness": 1.2, "valence": 1.0},
            "discovery_level": "balanced",
            "limit": 8,
        },
    )
    assert rec_resp.status_code == 200
    rec_data = rec_resp.get_json()
    assert len(rec_data["recommendations"]) == 8
    returned_ids = {r["track_id"] for r in rec_data["recommendations"]}
    assert nude["track_id"] not in returned_ids
    assert halle["track_id"] not in returned_ids


def test_recommend_validation_errors(client) -> None:
    resp = client.post("/api/recommend", json={"track_ids": []})
    assert resp.status_code == 400

    resp2 = client.post(
        "/api/recommend",
        json={"track_ids": ["nonexistent_track"], "adjustments": {"energy": 0.1}},
    )
    assert resp2.status_code == 400


def test_feedback_and_saved_persistence_affects_recommendations(client) -> None:
    nude = client.get("/api/songs/search?q=radiohead+nude").get_json()["results"][0]

    rec1 = client.post(
        "/api/recommend",
        json={"track_ids": [nude["track_id"]], "limit": 5},
    ).get_json()
    top_rec_id = rec1["recommendations"][0]["track_id"]
    second_rec_id = rec1["recommendations"][1]["track_id"]

    # Dislike top recommendation and save second recommendation
    fb_dislike = client.post(
        "/api/feedback",
        json={"track_id": top_rec_id, "feedback": "dislike"},
    )
    assert fb_dislike.status_code == 200

    fb_save = client.post(
        "/api/feedback",
        json={"track_id": second_rec_id, "feedback": "save"},
    )
    assert fb_save.status_code == 200

    saved_resp = client.get("/api/saved")
    assert saved_resp.status_code == 200
    saved_data = saved_resp.get_json()
    assert saved_data["count"] == 1
    assert saved_data["saved"][0]["track_id"] == second_rec_id

    # Subsequent recommendation excludes the disliked track
    rec2 = client.post(
        "/api/recommend",
        json={"track_ids": [nude["track_id"]], "limit": 5},
    ).get_json()
    rec2_ids = {r["track_id"] for r in rec2["recommendations"]}
    assert top_rec_id not in rec2_ids
    assert rec2["feedback_applied"] is True

    # Delete saved track
    del_resp = client.delete(f"/api/saved/{second_rec_id}")
    assert del_resp.status_code == 200
    assert client.get("/api/saved").get_json()["count"] == 0

    # Unknown track returns 404
    missing_fb = client.post("/api/feedback", json={"track_id": "missing_xyz", "feedback": "like"})
    assert missing_fb.status_code == 404
