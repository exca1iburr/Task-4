"""Catalogue loading, cleaning, scaling, and tag indexing for TuneMatch."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler

DEFAULT_NUMERICAL_FEATURES: list[str] = [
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

DEFAULT_FEATURE_BOUNDS: dict[str, dict[str, Any]] = {
    "tempo": {"label": "Tempo", "unit": "BPM", "min_bound": 0.0, "max_bound": 250.0, "step": 1.0},
    "energy": {"label": "Energy", "unit": "0-1 scale", "min_bound": 0.0, "max_bound": 1.0, "step": 0.01},
    "danceability": {"label": "Danceability", "unit": "0-1 scale", "min_bound": 0.0, "max_bound": 1.0, "step": 0.01},
    "acousticness": {"label": "Acousticness", "unit": "0-1 scale", "min_bound": 0.0, "max_bound": 1.0, "step": 0.01},
    "instrumentalness": {"label": "Instrumentalness", "unit": "0-1 scale", "min_bound": 0.0, "max_bound": 1.0, "step": 0.01},
    "valence": {"label": "Valence", "unit": "0-1 scale", "min_bound": 0.0, "max_bound": 1.0, "step": 0.01},
    "loudness": {"label": "Loudness", "unit": "dB", "min_bound": -60.0, "max_bound": 5.0, "step": 0.5},
    "speechiness": {"label": "Speechiness", "unit": "0-1 scale", "min_bound": 0.0, "max_bound": 1.0, "step": 0.01},
    "liveness": {"label": "Liveness", "unit": "0-1 scale", "min_bound": 0.0, "max_bound": 1.0, "step": 0.01},
}


def parse_genre_tags(raw_value: Any) -> frozenset[str]:
    """Parse pipe-, comma-, or iterable-formatted genre tags into normalized lowercase tokens."""
    if raw_value is None or (isinstance(raw_value, float) and np.isnan(raw_value)):
        return frozenset()
    if isinstance(raw_value, (list, tuple, set, frozenset)):
        tokens = [str(item).strip().lower() for item in raw_value if str(item).strip()]
        return frozenset(tokens)
    text = str(raw_value).strip()
    if not text:
        return frozenset()
    sep = "|" if "|" in text else ","
    return frozenset(part.strip().lower() for part in text.split(sep) if part.strip())


@dataclass
class CatalogueIndex:
    """Prepared in-memory catalogue with fitted scaler and separated metadata/features."""

    tracks_df: pd.DataFrame
    feature_names: list[str]
    feature_metadata: dict[str, dict[str, Any]]
    raw_matrix: np.ndarray
    scaled_matrix: np.ndarray
    scaler: StandardScaler
    imputer: SimpleImputer
    genre_tags: list[frozenset[str]]
    all_genres: list[str]
    track_id_to_pos: dict[str, int]
    missing_feature_mask: np.ndarray

    @property
    def size(self) -> int:
        return len(self.tracks_df)

    def has_track(self, track_id: str) -> bool:
        return track_id in self.track_id_to_pos

    def get_position(self, track_id: str) -> int:
        return self.track_id_to_pos[track_id]

    def get_track_record(self, track_id: str) -> dict[str, Any]:
        """Return metadata and real observed numerical features (None if originally missing)."""
        pos = self.track_id_to_pos[track_id]
        row = self.tracks_df.iloc[pos]
        features: dict[str, float | None] = {}
        for idx, feat in enumerate(self.feature_names):
            if self.missing_feature_mask[pos, idx]:
                features[feat] = None
            else:
                features[feat] = float(self.raw_matrix[pos, idx])

        record: dict[str, Any] = {
            "track_id": str(row["track_id"]),
            "title": str(row["title"]),
            "artists": str(row["artists"]),
            "primary_artist": str(row["primary_artist"]),
            "album": str(row.get("album", "")),
            "genre_tags": sorted(self.genre_tags[pos]),
            "popularity": int(row["popularity"]) if pd.notna(row.get("popularity")) else None,
            "duration_ms": int(row["duration_ms"]) if pd.notna(row.get("duration_ms")) else None,
            "explicit": bool(row["explicit"]) if pd.notna(row.get("explicit")) else False,
            "external_url": str(row["external_url"]) if pd.notna(row.get("external_url")) and row.get("external_url") else None,
            "features": features,
        }
        for extra in ("key", "mode", "time_signature"):
            if extra in row and pd.notna(row[extra]):
                record[extra] = int(row[extra])
        return record

    def scale_raw_vector(self, raw_vector: np.ndarray) -> np.ndarray:
        """Transform a 1D raw feature vector into the catalogue's fitted scaled space."""
        arr = np.asarray(raw_vector, dtype=np.float64).reshape(1, -1)
        return self.scaler.transform(arr)[0]


def load_feature_metadata(metadata_path: Path | None) -> dict[str, dict[str, Any]]:
    """Load feature metadata specs from JSON, falling back to documented defaults."""
    if metadata_path is not None and metadata_path.exists():
        payload = json.loads(metadata_path.read_text(encoding="utf-8"))
        num_meta = payload.get("numerical_features", {})
        if isinstance(num_meta, dict) and num_meta:
            return num_meta
    return dict(DEFAULT_FEATURE_BOUNDS)


def prepare_catalogue_index(
    df: pd.DataFrame,
    feature_metadata: dict[str, dict[str, Any]] | None = None,
    feature_names: list[str] | None = None,
) -> CatalogueIndex:
    """Clean, impute, scale, and index a tracks DataFrame without leaking metadata into model features."""
    if df.empty:
        raise ValueError("Cannot build CatalogueIndex from an empty DataFrame.")

    required_id_cols = {"track_id", "title", "artists"}
    missing_id = required_id_cols - set(df.columns)
    if missing_id:
        raise ValueError(f"Catalogue DataFrame missing required identifier columns: {sorted(missing_id)}")

    work = df.copy()
    work["track_id"] = work["track_id"].astype(str).str.strip()
    work["title"] = work["title"].fillna("").astype(str).str.strip()
    work["artists"] = work["artists"].fillna("").astype(str).str.strip()
    work = work[(work["track_id"] != "") & (work["title"] != "") & (work["artists"] != "")]
    work = work.drop_duplicates(subset=["track_id"]).reset_index(drop=True)

    if "primary_artist" not in work.columns:
        work["primary_artist"] = work["artists"].str.split(";").str[0].str.strip()
    else:
        work["primary_artist"] = work["primary_artist"].fillna(
            work["artists"].str.split(";").str[0]
        ).astype(str).str.strip()

    if "genre_tags" not in work.columns:
        work["genre_tags"] = ""

    meta_specs = feature_metadata or dict(DEFAULT_FEATURE_BOUNDS)
    candidate_features = feature_names or list(DEFAULT_NUMERICAL_FEATURES)
    available_features = [col for col in candidate_features if col in work.columns]
    if not available_features:
        raise ValueError("Catalogue DataFrame contains none of the expected numerical feature columns.")

    # Coerce numerical features cleanly; keep track of genuinely missing cells before imputation
    raw_df = work[available_features].apply(pd.to_numeric, errors="coerce")
    # Drop features that are 100% missing across the entire catalogue
    valid_features = [col for col in available_features if raw_df[col].notna().any()]
    if not valid_features:
        raise ValueError("All numerical feature columns contain only missing values.")
    raw_df = raw_df[valid_features]

    # Drop tracks where every single numerical feature is missing
    all_missing = raw_df.isna().all(axis=1)
    if all_missing.any():
        work = work.loc[~all_missing].reset_index(drop=True)
        raw_df = raw_df.loc[~all_missing].reset_index(drop=True)

    missing_mask = raw_df.isna().to_numpy(dtype=bool)
    imputer = SimpleImputer(strategy="median")
    imputed_matrix = imputer.fit_transform(raw_df.to_numpy(dtype=np.float64))

    scaler = StandardScaler()
    scaled_matrix = scaler.fit_transform(imputed_matrix)

    parsed_tags = [parse_genre_tags(val) for val in work["genre_tags"]]
    all_genres = sorted({tag for tags in parsed_tags for tag in tags})
    id_to_pos = {tid: idx for idx, tid in enumerate(work["track_id"])}

    resolved_meta: dict[str, dict[str, Any]] = {}
    for idx, feat in enumerate(valid_features):
        base = dict(meta_specs.get(feat, DEFAULT_FEATURE_BOUNDS.get(feat, {})))
        col_vals = imputed_matrix[:, idx]
        base.setdefault("label", feat.replace("_", " ").title())
        base.setdefault("unit", "value")
        base.setdefault("min_bound", float(np.min(col_vals)))
        base.setdefault("max_bound", float(np.max(col_vals)))
        base["observed_min"] = float(np.min(col_vals))
        base["observed_max"] = float(np.max(col_vals))
        base["observed_mean"] = float(np.mean(col_vals))
        base["observed_std"] = float(np.std(col_vals))
        resolved_meta[feat] = base

    return CatalogueIndex(
        tracks_df=work,
        feature_names=valid_features,
        feature_metadata=resolved_meta,
        raw_matrix=imputed_matrix,
        scaled_matrix=scaled_matrix,
        scaler=scaler,
        imputer=imputer,
        genre_tags=parsed_tags,
        all_genres=all_genres,
        track_id_to_pos=id_to_pos,
        missing_feature_mask=missing_mask,
    )


def load_catalogue(
    catalogue_path: Path | str,
    metadata_path: Path | str | None = None,
) -> CatalogueIndex:
    """Load a CSV or Parquet catalogue file and build a ready CatalogueIndex."""
    path = Path(catalogue_path)
    if not path.exists():
        raise FileNotFoundError(f"Catalogue file not found: {path}")

    if path.suffix.lower() == ".parquet":
        df = pd.read_parquet(path)
    else:
        df = pd.read_csv(path)

    meta_p = Path(metadata_path) if metadata_path is not None else None
    feature_meta = load_feature_metadata(meta_p)
    return prepare_catalogue_index(df, feature_metadata=feature_meta)
