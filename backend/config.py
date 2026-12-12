"""Application configuration for TuneMatch Flask backend."""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def resolve_default_catalogue_path() -> Path:
    """Prefer the full local MVP Parquet catalogue, falling back to the committed sample CSV."""
    env_path = os.getenv("CATALOGUE_PATH")
    if env_path:
        candidate = Path(env_path)
        return candidate if candidate.is_absolute() else PROJECT_ROOT / candidate

    mvp_path = PROJECT_ROOT / "data" / "tracks_mvp.parquet"
    if mvp_path.exists():
        return mvp_path
    return PROJECT_ROOT / "data" / "sample_tracks.csv"


class Config:
    """Default configuration values for TuneMatch."""

    CATALOGUE_PATH: Path = resolve_default_catalogue_path()
    FEATURE_METADATA_PATH: Path = PROJECT_ROOT / "data" / "feature_metadata.json"
    DATABASE_PATH: Path = Path(
        os.getenv("DATABASE_PATH", str(PROJECT_ROOT / "backend" / "database" / "tunematch.db"))
    )
    CORS_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",")
        if origin.strip()
    ]
    DEFAULT_RECOMMENDATION_LIMIT: int = 10
    MAX_RECOMMENDATION_LIMIT: int = 50
    MAX_SEARCH_LIMIT: int = 50
