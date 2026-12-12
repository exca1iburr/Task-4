"""SQLite helper functions for storing and retrieving feedback and saved tracks."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"
VALID_REACTIONS = frozenset({"like", "dislike", "hide"})


def _connect(db_path: Path | str) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Path | str) -> None:
    """Create database tables if they do not exist."""
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with _connect(db_path) as conn:
        conn.executescript(schema_sql)


def _upsert_track_metadata(conn: sqlite3.Connection, track_record: dict[str, Any]) -> None:
    tags = track_record.get("genre_tags", [])
    tags_str = "|".join(tags) if isinstance(tags, list) else str(tags)
    conn.execute(
        """
        INSERT INTO tracks (track_id, title, artists, album, genre_tags, external_url)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(track_id) DO UPDATE SET
            title = excluded.title,
            artists = excluded.artists,
            album = excluded.album,
            genre_tags = excluded.genre_tags,
            external_url = excluded.external_url
        """,
        (
            track_record["track_id"],
            track_record["title"],
            track_record["artists"],
            track_record.get("album", ""),
            tags_str,
            track_record.get("external_url"),
        ),
    )


def record_feedback(
    db_path: Path | str,
    track_record: dict[str, Any],
    feedback_value: str,
    session_id: str = "default",
) -> dict[str, Any]:
    """Persist a like/dislike/hide reaction, save action, or clear an existing reaction."""
    action = str(feedback_value).strip().lower()
    track_id = str(track_record["track_id"])

    with _connect(db_path) as conn:
        _upsert_track_metadata(conn, track_record)

        if action == "save":
            conn.execute(
                """
                INSERT INTO saved_tracks (track_id, session_id)
                VALUES (?, ?)
                ON CONFLICT(track_id, session_id) DO NOTHING
                """,
                (track_id, session_id),
            )
        elif action == "clear":
            conn.execute(
                "DELETE FROM feedback WHERE track_id = ? AND session_id = ?",
                (track_id, session_id),
            )
        elif action in VALID_REACTIONS:
            conn.execute(
                """
                INSERT INTO feedback (track_id, feedback, session_id)
                VALUES (?, ?, ?)
                ON CONFLICT(track_id, session_id) DO UPDATE SET
                    feedback = excluded.feedback,
                    created_at = CURRENT_TIMESTAMP
                """,
                (track_id, action, session_id),
            )
        else:
            raise ValueError(
                f"Invalid feedback '{feedback_value}'. Expected one of: like, dislike, hide, save, clear."
            )

    return get_feedback_summary(db_path, session_id=session_id)


def get_feedback_summary(db_path: Path | str, session_id: str = "default") -> dict[str, Any]:
    """Return liked, disliked, and hidden track IDs along with per-track reaction map."""
    with _connect(db_path) as conn:
        rows = conn.execute(
            "SELECT track_id, feedback FROM feedback WHERE session_id = ? ORDER BY created_at DESC",
            (session_id,),
        ).fetchall()
        saved_rows = conn.execute(
            "SELECT track_id FROM saved_tracks WHERE session_id = ? ORDER BY created_at DESC",
            (session_id,),
        ).fetchall()

    liked: list[str] = []
    disliked: list[str] = []
    hidden: list[str] = []
    by_track: dict[str, str] = {}

    for row in rows:
        tid = str(row["track_id"])
        fb = str(row["feedback"])
        by_track[tid] = fb
        if fb == "like":
            liked.append(tid)
        elif fb == "dislike":
            disliked.append(tid)
        elif fb == "hide":
            hidden.append(tid)

    saved_ids = [str(row["track_id"]) for row in saved_rows]

    return {
        "liked": liked,
        "disliked": disliked,
        "hidden": hidden,
        "saved_ids": saved_ids,
        "by_track": by_track,
    }


def save_track(
    db_path: Path | str,
    track_record: dict[str, Any],
    session_id: str = "default",
) -> None:
    """Save a track to saved_tracks for the given session."""
    with _connect(db_path) as conn:
        _upsert_track_metadata(conn, track_record)
        conn.execute(
            """
            INSERT INTO saved_tracks (track_id, session_id)
            VALUES (?, ?)
            ON CONFLICT(track_id, session_id) DO NOTHING
            """,
            (track_record["track_id"], session_id),
        )


def remove_saved_track(
    db_path: Path | str,
    track_id: str,
    session_id: str = "default",
) -> bool:
    """Delete a track from saved_tracks; returns True if a row was removed."""
    with _connect(db_path) as conn:
        cursor = conn.execute(
            "DELETE FROM saved_tracks WHERE track_id = ? AND session_id = ?",
            (track_id, session_id),
        )
        return cursor.rowcount > 0


def get_saved_tracks(db_path: Path | str, session_id: str = "default") -> list[dict[str, Any]]:
    """Return saved tracks ordered most-recent first."""
    with _connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT s.saved_id, s.track_id, s.created_at,
                   t.title, t.artists, t.album, t.genre_tags, t.external_url
            FROM saved_tracks s
            JOIN tracks t ON s.track_id = t.track_id
            WHERE s.session_id = ?
            ORDER BY s.created_at DESC, s.saved_id DESC
            """,
            (session_id,),
        ).fetchall()

    results: list[dict[str, Any]] = []
    for row in rows:
        raw_tags = str(row["genre_tags"] or "")
        results.append(
            {
                "saved_id": int(row["saved_id"]),
                "track_id": str(row["track_id"]),
                "title": str(row["title"]),
                "artists": str(row["artists"]),
                "album": str(row["album"] or ""),
                "genre_tags": [t for t in raw_tags.split("|") if t],
                "external_url": row["external_url"],
                "created_at": str(row["created_at"]),
            }
        )
    return results


def cache_external_tracks(db_path: Path | str, records: list[dict[str, Any]]) -> None:
    """Cache resolved external metadata records (e.g. MusicBrainz) in SQLite."""
    if not records:
        return
    with _connect(db_path) as conn:
        for rec in records:
            tags = rec.get("genre_tags", [])
            tags_str = "|".join(tags) if isinstance(tags, list) else str(tags)
            conn.execute(
                """
                INSERT INTO external_tracks (
                    track_id, mbid, title, artists, primary_artist, album,
                    duration_ms, genre_tags, external_url
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(track_id) DO UPDATE SET
                    title = excluded.title,
                    artists = excluded.artists,
                    primary_artist = excluded.primary_artist,
                    album = excluded.album,
                    duration_ms = excluded.duration_ms,
                    genre_tags = CASE
                        WHEN length(excluded.genre_tags) > 0 THEN excluded.genre_tags
                        ELSE external_tracks.genre_tags
                    END,
                    external_url = excluded.external_url,
                    cached_at = CURRENT_TIMESTAMP
                """,
                (
                    rec["track_id"],
                    rec.get("mbid", rec["track_id"].replace("mb:", "")),
                    rec["title"],
                    rec["artists"],
                    rec.get("primary_artist", rec["artists"]),
                    rec.get("album", ""),
                    rec.get("duration_ms"),
                    tags_str,
                    rec.get("external_url"),
                ),
            )


def get_external_tracks(
    db_path: Path | str,
    track_ids: list[str],
) -> dict[str, dict[str, Any]]:
    """Retrieve cached external track metadata keyed by track_id."""
    if not track_ids:
        return {}
    placeholders = ",".join("?" for _ in track_ids)
    with _connect(db_path) as conn:
        rows = conn.execute(
            f"""
            SELECT track_id, mbid, title, artists, primary_artist, album,
                   duration_ms, genre_tags, external_url
            FROM external_tracks
            WHERE track_id IN ({placeholders})
            """,
            tuple(track_ids),
        ).fetchall()

    out: dict[str, dict[str, Any]] = {}
    for row in rows:
        raw_tags = str(row["genre_tags"] or "")
        out[str(row["track_id"])] = {
            "track_id": str(row["track_id"]),
            "mbid": str(row["mbid"]),
            "source": "musicbrainz",
            "has_audio_features": False,
            "title": str(row["title"]),
            "artists": str(row["artists"]),
            "primary_artist": str(row["primary_artist"]),
            "album": str(row["album"] or ""),
            "duration_ms": int(row["duration_ms"]) if row["duration_ms"] is not None else None,
            "genre_tags": [t for t in raw_tags.split("|") if t],
            "external_url": row["external_url"],
            "features": {},
        }
    return out
