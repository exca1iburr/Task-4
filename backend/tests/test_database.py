"""Tests for SQLite feedback and saved tracks persistence."""

from pathlib import Path

import pytest

from backend.database.db import (
    get_feedback_summary,
    get_saved_tracks,
    init_db,
    record_feedback,
    remove_saved_track,
)


def _sample_track(tid: str = "t_001") -> dict:
    return {
        "track_id": tid,
        "title": "Test Track",
        "artists": "Test Artist",
        "album": "Test Album",
        "genre_tags": ["indie", "alt-rock"],
        "external_url": f"https://open.spotify.com/track/{tid}",
    }


def test_feedback_upsert_and_clear(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    init_db(db_path)

    track = _sample_track("t1")
    summary = record_feedback(db_path, track, "like")
    assert summary["liked"] == ["t1"]
    assert summary["by_track"]["t1"] == "like"

    # Changing reaction updates cleanly instead of duplicating
    summary = record_feedback(db_path, track, "dislike")
    assert summary["liked"] == []
    assert summary["disliked"] == ["t1"]
    assert summary["by_track"]["t1"] == "dislike"

    # Clearing removes reaction
    summary = record_feedback(db_path, track, "clear")
    assert summary["disliked"] == []
    assert "t1" not in summary["by_track"]


def test_saved_tracks_lifecycle(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    init_db(db_path)

    track = _sample_track("t2")
    record_feedback(db_path, track, "save")
    saved = get_saved_tracks(db_path)
    assert len(saved) == 1
    assert saved[0]["track_id"] == "t2"
    assert saved[0]["genre_tags"] == ["indie", "alt-rock"]

    assert remove_saved_track(db_path, "t2") is True
    assert remove_saved_track(db_path, "t2") is False
    assert get_saved_tracks(db_path) == []


def test_invalid_feedback_raises_value_error(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    init_db(db_path)
    with pytest.raises(ValueError):
        record_feedback(db_path, _sample_track("t3"), "favorite")
