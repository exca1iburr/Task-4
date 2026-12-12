# TuneMatch Architecture

## Overview

TuneMatch separates the recommendation engine (`backend/recommender/`), HTTP orchestration (`backend/routes/`, `backend/services/`), SQLite persistence (`backend/database/`), and React interface (`frontend/src/`).

```text
React + Vite Frontend (localhost:5173)
        |  HTTP / JSON (/api proxy)
        v
Flask Backend (127.0.0.1:5000)
  ├── /api/songs/search      -> services/song_search.py
  ├── /api/catalogue/info    -> services/metadata_service.py
  ├── /api/analyse           -> services/metadata_service.py -> recommender/profile_builder.py
  ├── /api/recommend         -> recommender/ranking.py + database/db.py
  └── /api/feedback, /saved  -> database/db.py (SQLite)
```

## Recommendation Pipeline

1. **Catalogue Indexing (`preprocessing.py`):**
   - Loads `data/tracks_mvp.parquet` (or `data/sample_tracks.csv`).
   - Keeps identifiers/metadata separate from numerical columns.
   - Tracks genuinely missing cells (`missing_feature_mask`) so track inspection never fabricates values, while imputing medians and fitting a single `StandardScaler` on the catalogue.
2. **Profile Construction (`profile_builder.py`):**
   - Aggregates reference tracks into `raw_mean`, `scaled_mean`, and `tag_frequencies`.
   - Applies validated user `adjustments`, `target_values`, or `directions` (`less`, `similar`, `more`), clamping within documented bounds and transforming into scaled space with the catalogue's fitted scaler.
   - Keeps `feature_weights` separate from targets.
3. **Scoring & Discovery Strategies (`similarity.py`, `ranking.py`):**
   - Computes weighted Euclidean distance (`numerical_similarity`) and weighted Jaccard tag overlap (`tag_similarity`), blended via `alpha` and `beta`.
   - Excludes reference tracks by default, filters `excluded_tags`, `disliked`/`hidden` feedback, and optional `explicit` or reference-artist exclusions.
   - Applies `familiar`, `balanced`, or `exploratory` reranking with artist repetition caps and genre-variety penalties.
4. **Explanations (`explanations.py`):**
   - Compares each candidate's real values against both the reference baseline and user target to classify features (`shifted_as_requested`, `aligned`, `tradeoff`, `ignored`) and produce truthful text summaries.
