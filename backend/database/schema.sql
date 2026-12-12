-- TuneMatch SQLite schema for user feedback and saved recommendations

CREATE TABLE IF NOT EXISTS tracks (
    track_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    artists TEXT NOT NULL,
    album TEXT,
    genre_tags TEXT NOT NULL,
    external_url TEXT
);

CREATE TABLE IF NOT EXISTS feedback (
    feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
    track_id TEXT NOT NULL,
    feedback TEXT NOT NULL CHECK (feedback IN ('like', 'dislike', 'hide')),
    session_id TEXT NOT NULL DEFAULT 'default',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (track_id, session_id)
);

CREATE TABLE IF NOT EXISTS saved_tracks (
    saved_id INTEGER PRIMARY KEY AUTOINCREMENT,
    track_id TEXT NOT NULL,
    session_id TEXT NOT NULL DEFAULT 'default',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (track_id, session_id)
);

CREATE TABLE IF NOT EXISTS external_tracks (
    track_id TEXT PRIMARY KEY,
    mbid TEXT NOT NULL,
    title TEXT NOT NULL,
    artists TEXT NOT NULL,
    primary_artist TEXT NOT NULL,
    album TEXT,
    duration_ms INTEGER,
    genre_tags TEXT NOT NULL,
    external_url TEXT,
    cached_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
