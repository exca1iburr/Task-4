"""Download, inspect, and clean the TuneMatch local music catalogue.

Source dataset: maharshipandya/spotify-tracks-dataset (Hugging Face mirror, ODbL).
No paid API or Spotify credentials are required.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd
import requests

DATASET_URL = (
    "https://huggingface.co/datasets/maharshipandya/spotify-tracks-dataset/"
    "resolve/main/dataset.csv"
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
RAW_CSV_PATH = RAW_DIR / "spotify_tracks_raw.csv"
MVP_PARQUET_PATH = PROJECT_ROOT / "data" / "tracks_mvp.parquet"
SAMPLE_CSV_PATH = PROJECT_ROOT / "data" / "sample_tracks.csv"
FEATURE_METADATA_PATH = PROJECT_ROOT / "data" / "feature_metadata.json"

NUMERICAL_FEATURES: list[str] = [
    "tempo",
    "energy",
    "danceability",
    "acousticness",
    "instrumentalness",
    "valence",
    "loudness",
    "speechiness",
    "liveness",
]

DISCRETE_MUSICAL_METADATA: list[str] = ["key", "mode", "time_signature"]

# Provenance and documented scale bounds for numerical features present in the dataset.
FEATURE_SPECIFICATIONS: dict[str, dict[str, Any]] = {
    "tempo": {
        "label": "Tempo",
        "unit": "BPM",
        "description": "Estimated overall tempo of the track in beats per minute.",
        "min_bound": 0.0,
        "max_bound": 250.0,
        "step": 1.0,
        "source": "maharshipandya/spotify-tracks-dataset (Spotify audio descriptors)",
    },
    "energy": {
        "label": "Energy",
        "unit": "0-1 scale",
        "description": "Perceptual measure of intensity and activity (0.0 to 1.0).",
        "min_bound": 0.0,
        "max_bound": 1.0,
        "step": 0.01,
        "source": "maharshipandya/spotify-tracks-dataset (Spotify audio descriptors)",
    },
    "danceability": {
        "label": "Danceability",
        "unit": "0-1 scale",
        "description": "Suitability for dancing based on tempo, rhythm stability, and beat strength (0.0 to 1.0).",
        "min_bound": 0.0,
        "max_bound": 1.0,
        "step": 0.01,
        "source": "maharshipandya/spotify-tracks-dataset (Spotify audio descriptors)",
    },
    "acousticness": {
        "label": "Acousticness",
        "unit": "0-1 scale",
        "description": "Confidence measure from 0.0 to 1.0 of whether the track is acoustic.",
        "min_bound": 0.0,
        "max_bound": 1.0,
        "step": 0.01,
        "source": "maharshipandya/spotify-tracks-dataset (Spotify audio descriptors)",
    },
    "instrumentalness": {
        "label": "Instrumentalness",
        "unit": "0-1 scale",
        "description": "Likelihood that a track contains no vocals (0.0 to 1.0).",
        "min_bound": 0.0,
        "max_bound": 1.0,
        "step": 0.01,
        "source": "maharshipandya/spotify-tracks-dataset (Spotify audio descriptors)",
    },
    "valence": {
        "label": "Valence",
        "unit": "0-1 scale",
        "description": "Musical positiveness conveyed by a track (0.0 low/somber to 1.0 cheerful).",
        "min_bound": 0.0,
        "max_bound": 1.0,
        "step": 0.01,
        "source": "maharshipandya/spotify-tracks-dataset (Spotify audio descriptors)",
    },
    "loudness": {
        "label": "Loudness",
        "unit": "dB",
        "description": "Overall average loudness in decibels (typically -60 to 0 dB).",
        "min_bound": -60.0,
        "max_bound": 5.0,
        "step": 0.5,
        "source": "maharshipandya/spotify-tracks-dataset (Spotify audio descriptors)",
    },
    "speechiness": {
        "label": "Speechiness",
        "unit": "0-1 scale",
        "description": "Presence of spoken words in a track (0.0 to 1.0).",
        "min_bound": 0.0,
        "max_bound": 1.0,
        "step": 0.01,
        "source": "maharshipandya/spotify-tracks-dataset (Spotify audio descriptors)",
    },
    "liveness": {
        "label": "Liveness",
        "unit": "0-1 scale",
        "description": "Detects audience presence in the recording (0.0 to 1.0).",
        "min_bound": 0.0,
        "max_bound": 1.0,
        "step": 0.01,
        "source": "maharshipandya/spotify-tracks-dataset (Spotify audio descriptors)",
    },
}


def download_raw_dataset(url: str = DATASET_URL, dest: Path = RAW_CSV_PATH, force: bool = False) -> Path:
    """Download the raw CSV dataset if not already cached locally."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and not force:
        print(f"Using cached raw dataset: {dest} ({dest.stat().st_size:,} bytes)")
        return dest

    print(f"Downloading raw dataset from {url}...")
    with requests.get(url, stream=True, timeout=60) as response:
        response.raise_for_status()
        with dest.open("wb") as f:
            for chunk in response.iter_content(chunk_size=1024 * 256):
                if chunk:
                    f.write(chunk)
    print(f"Downloaded to {dest} ({dest.stat().st_size:,} bytes)")
    return dest


def inspect_raw_dataset(raw_path: Path) -> dict[str, Any]:
    """Print and return factual inspection statistics for the raw dataset."""
    df = pd.read_csv(raw_path)
    # Drop unnamed index column if present
    unnamed_cols = [c for c in df.columns if c.startswith("Unnamed:")]
    if unnamed_cols:
        print(f"Found index-like columns: {unnamed_cols}")

    null_counts = df.isna().sum()
    non_zero_nulls = {col: int(cnt) for col, cnt in null_counts.items() if cnt > 0}
    unique_track_ids = int(df["track_id"].nunique()) if "track_id" in df.columns else 0
    unique_genres = int(df["track_genre"].nunique()) if "track_genre" in df.columns else 0

    summary: dict[str, Any] = {
        "rows": int(len(df)),
        "columns": list(df.columns),
        "non_zero_nulls": non_zero_nulls,
        "unique_track_ids": unique_track_ids,
        "unique_genres": unique_genres,
    }

    print(f"\n=== Raw Dataset Summary ===")
    print(f"Rows: {summary['rows']:,}")
    print(f"Columns ({len(summary['columns'])}): {summary['columns']}")
    print(f"Unique track_id count: {unique_track_ids:,}")
    print(f"Unique track_genre count: {unique_genres}")
    print(f"Columns with nulls: {non_zero_nulls}")

    available_num = [c for c in NUMERICAL_FEATURES if c in df.columns]
    if available_num:
        print("\n=== Numerical Feature Ranges ===")
        stats = df[available_num].describe().T[["min", "25%", "50%", "75%", "max"]]
        print(stats.to_string())

    return summary


def _normalize_text(value: str) -> str:
    return " ".join(str(value).strip().lower().split())


def clean_and_deduplicate(df: pd.DataFrame) -> pd.DataFrame:
    """Clean raw rows, drop missing core fields, and aggregate multi-genre track_ids."""
    drop_cols = [c for c in df.columns if c.startswith("Unnamed:")]
    if drop_cols:
        df = df.drop(columns=drop_cols)

    required_cols = ["track_id", "track_name", "artists", "track_genre", *NUMERICAL_FEATURES]
    missing_cols = [c for c in required_cols if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Raw dataset is missing expected columns: {missing_cols}")

    df = df.dropna(subset=["track_id", "track_name", "artists", "track_genre", *NUMERICAL_FEATURES]).copy()
    df["track_id"] = df["track_id"].astype(str).str.strip()
    df["track_name"] = df["track_name"].astype(str).str.strip()
    df["artists"] = df["artists"].astype(str).str.strip()
    df["album_name"] = df["album_name"].fillna("").astype(str).str.strip()
    df["track_genre"] = df["track_genre"].astype(str).str.strip().str.lower()

    # Remove empty titles/artists, invalid zero/negative duration, and unestimated zero-tempo noise tracks
    df = df[(df["track_id"] != "") & (df["track_name"] != "") & (df["artists"] != "")]
    if "duration_ms" in df.columns:
        df = df[df["duration_ms"] > 0]
    df = df[df["tempo"] > 0]

    # Aggregate duplicate track_id rows (same song appearing across multiple genres)
    agg_spec: dict[str, Any] = {
        "track_name": "first",
        "artists": "first",
        "album_name": "first",
        "popularity": "max",
        "duration_ms": "first",
        "explicit": "max",
        "key": "first",
        "mode": "first",
        "time_signature": "first",
        "track_genre": lambda genres: sorted(set(g for g in genres if g)),
    }
    for feat in NUMERICAL_FEATURES:
        agg_spec[feat] = "first"

    grouped = df.groupby("track_id", as_index=False, sort=False).agg(agg_spec)

    # Extract primary artist (first semicolon-separated artist) for diversity & dedup
    grouped["primary_artist"] = grouped["artists"].str.split(";").str[0].str.strip()
    grouped["_dedup_key"] = (
        grouped["track_name"].map(_normalize_text)
        + "||"
        + grouped["primary_artist"].map(_normalize_text)
    )

    # Merge genre tags across exact (title, primary_artist) re-uploads/versions while keeping highest popularity record
    grouped = grouped.sort_values(by=["popularity", "track_id"], ascending=[False, True])

    def _merge_tag_lists(series: pd.Series) -> list[str]:
        merged: set[str] = set()
        for item in series:
            merged.update(item)
        return sorted(merged)

    dedup_agg: dict[str, Any] = {
        "track_id": "first",
        "track_name": "first",
        "artists": "first",
        "primary_artist": "first",
        "album_name": "first",
        "popularity": "max",
        "duration_ms": "first",
        "explicit": "max",
        "key": "first",
        "mode": "first",
        "time_signature": "first",
        "track_genre": _merge_tag_lists,
    }
    for feat in NUMERICAL_FEATURES:
        dedup_agg[feat] = "first"

    deduped = grouped.groupby("_dedup_key", as_index=False, sort=False).agg(dedup_agg)
    deduped = deduped.drop(columns=["_dedup_key"])

    # Rename into canonical TuneMatch schema
    deduped = deduped.rename(
        columns={
            "track_name": "title",
            "album_name": "album",
            "track_genre": "genre_tags",
        }
    )
    deduped["genre_tags"] = deduped["genre_tags"].apply(lambda tags: "|".join(tags))
    deduped["explicit"] = deduped["explicit"].astype(bool)
    deduped["external_url"] = "https://open.spotify.com/track/" + deduped["track_id"]

    # Enforce deterministic column order
    canonical_cols = [
        "track_id",
        "title",
        "artists",
        "primary_artist",
        "album",
        "genre_tags",
        "duration_ms",
        "explicit",
        "popularity",
        *DISCRETE_MUSICAL_METADATA,
        *NUMERICAL_FEATURES,
        "external_url",
    ]
    return deduped[canonical_cols].reset_index(drop=True)


def build_stratified_subset(
    df: pd.DataFrame,
    target_size: int,
    seed: int = 42,
    anchor_queries: list[tuple[str, str]] | None = None,
) -> pd.DataFrame:
    """Create a reproducible genre-stratified MVP subset preserving anchor demo tracks."""
    if target_size <= 0 or target_size >= len(df):
        return df.copy()

    selected_indices: list[int] = []
    if anchor_queries:
        title_lower = df["title"].str.lower()
        artists_lower = df["artists"].str.lower()
        for q_title, q_artist in anchor_queries:
            matches = df[
                title_lower.str.contains(q_title.lower(), regex=False)
                & artists_lower.str.contains(q_artist.lower(), regex=False)
            ]
            selected_indices.extend(matches.index.tolist())

    selected_set = set(selected_indices)
    remaining_budget = max(0, target_size - len(selected_set))

    pool = df.drop(index=list(selected_set)).copy()
    pool["_primary_genre"] = pool["genre_tags"].str.split("|").str[0]
    genre_groups = pool.groupby("_primary_genre", sort=True)
    n_genres = len(genre_groups)
    per_genre_quota = max(1, remaining_budget // max(1, n_genres))

    sampled_parts: list[pd.DataFrame] = []
    for _, group in genre_groups:
        take = min(len(group), per_genre_quota)
        # Blend top-popularity tracks and random stratified tracks so demos include recognizable and exploratory music
        top_half = min(take, max(1, take // 2))
        top_rows = group.sort_values("popularity", ascending=False).head(top_half)
        rest_pool = group.drop(index=top_rows.index)
        rest_take = take - len(top_rows)
        if rest_take > 0 and len(rest_pool) > 0:
            rand_rows = rest_pool.sample(n=min(rest_take, len(rest_pool)), random_state=seed)
            sampled_parts.append(pd.concat([top_rows, rand_rows]))
        else:
            sampled_parts.append(top_rows)

    sampled = pd.concat(sampled_parts) if sampled_parts else pool.iloc[0:0]
    sampled = sampled.drop(columns=["_primary_genre"], errors="ignore")

    if len(sampled) < remaining_budget:
        extra_pool = pool.drop(index=sampled.index).drop(columns=["_primary_genre"], errors="ignore")
        extra_take = min(len(extra_pool), remaining_budget - len(sampled))
        if extra_take > 0:
            sampled = pd.concat([sampled, extra_pool.sample(n=extra_take, random_state=seed)])

    anchor_df = df.loc[sorted(selected_set)] if selected_set else df.iloc[0:0]
    combined = pd.concat([anchor_df, sampled], ignore_index=True)
    return combined.drop_duplicates(subset=["track_id"]).head(target_size).reset_index(drop=True)


def write_feature_metadata(df: pd.DataFrame, dest: Path = FEATURE_METADATA_PATH) -> None:
    """Persist observed feature distributions and documented provenance to JSON."""
    features_doc: dict[str, Any] = {}
    for feat, spec in FEATURE_SPECIFICATIONS.items():
        if feat in df.columns:
            col = df[feat]
            features_doc[feat] = {
                **spec,
                "observed_min": round(float(col.min()), 4),
                "observed_max": round(float(col.max()), 4),
                "observed_mean": round(float(col.mean()), 4),
                "observed_std": round(float(col.std()), 4),
            }

    payload = {
        "dataset_name": "maharshipandya/spotify-tracks-dataset (cleaned TuneMatch subset)",
        "license": "ODbL (Open Database License); Spotify-derived audio descriptors",
        "catalogue_tracks": int(len(df)),
        "numerical_features": features_doc,
        "discrete_musical_metadata": DISCRETE_MUSICAL_METADATA,
        "missing_from_dataset": ["mood_tags", "album_artwork_url"],
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Wrote feature metadata to {dest}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare TuneMatch local music catalogue.")
    parser.add_argument("--inspect-only", action="store_true", help="Download and print raw dataset summary only.")
    parser.add_argument("--force-download", action="store_true", help="Re-download raw CSV even if cached.")
    parser.add_argument("--mvp-size", type=int, default=0, help="Target size of MVP catalogue (0 = keep all cleaned tracks).")
    parser.add_argument("--sample-size", type=int, default=600, help="Target size of committed sample CSV.")
    args = parser.parse_args()

    raw_path = download_raw_dataset(force=args.force_download)
    inspect_raw_dataset(raw_path)

    if args.inspect_only:
        return

    raw_df = pd.read_csv(raw_path)
    cleaned_df = clean_and_deduplicate(raw_df)
    print(f"\nCleaned & deduplicated unique tracks: {len(cleaned_df):,}")

    anchors = [
        ("nude", "radiohead"),
        ("no surprises", "radiohead"),
        ("creep", "radiohead"),
        ("hallelujah", "jeff buckley"),
    ]
    mvp_df = build_stratified_subset(cleaned_df, target_size=args.mvp_size, anchor_queries=anchors)
    sample_df = build_stratified_subset(mvp_df, target_size=args.sample_size, anchor_queries=anchors)

    MVP_PARQUET_PATH.parent.mkdir(parents=True, exist_ok=True)
    mvp_df.to_parquet(MVP_PARQUET_PATH, index=False)
    sample_df.to_csv(SAMPLE_CSV_PATH, index=False)
    write_feature_metadata(mvp_df, FEATURE_METADATA_PATH)

    print(f"Saved MVP catalogue: {MVP_PARQUET_PATH} ({len(mvp_df):,} tracks)")
    print(f"Saved sample catalogue: {SAMPLE_CSV_PATH} ({len(sample_df):,} tracks)")


if __name__ == "__main__":
    main()
