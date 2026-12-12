# TuneMatch Local Music Catalogue

## Source & Licensing

- **Dataset:** [`maharshipandya/spotify-tracks-dataset`](https://huggingface.co/datasets/maharshipandya/spotify-tracks-dataset) (Hugging Face mirror of the Kaggle Spotify Tracks Dataset).
- **License:** Open Database License (ODbL). Audio descriptors originate from Spotify's track audio analysis metadata; no copyrighted audio files or paid API keys are stored or required.

## Raw Dataset Inspection

Inspecting `dataset.csv` (114,000 rows, 21 columns) via `scripts/prepare_dataset.py --inspect-only`:

- **Raw columns:** `Unnamed: 0`, `track_id`, `artists`, `album_name`, `track_name`, `popularity`, `duration_ms`, `explicit`, `danceability`, `energy`, `key`, `loudness`, `mode`, `speechiness`, `acousticness`, `instrumentalness`, `liveness`, `valence`, `tempo`, `time_signature`, `track_genre`.
- **Unique `track_id`s:** 89,741 (tracks appearing under multiple genres appear as multiple rows).
- **Unique `track_genre` labels:** 114.
- **Missing values:** 1 row with null `artists` / `album_name` / `track_name`.
- **Anomalies:** 157 rows with `tempo == 0.0` (predominantly `sleep` white-noise/ambient entries) and 1 row with `duration_ms <= 0`.

## Cleaning & Preparation Pipeline

Running `scripts/prepare_dataset.py` performs deterministic local preparation:

1. Drops index column `Unnamed: 0` and rows missing required metadata or features.
2. Filters out invalid `duration_ms <= 0` and unmeasured `tempo <= 0` rows.
3. Deduplicates repeated `track_id`s and exact `(title, primary_artist)` pairs while merging all associated `track_genre` labels into pipe-separated `genre_tags` (`80,834` unique cleaned tracks).
4. Builds:
   - `data/tracks_mvp.parquet` (80,834-track full cleaned local catalogue, git-ignored).
   - `data/sample_tracks.csv` (600-track stratified sample committed for tests and instant offline demos).
   - `data/feature_metadata.json` (documented feature units, bounds, and observed summary stats).

## Limitations & Missing Fields

- **No mood/theme tags** exist in this dataset and none are fabricated.
- **No album artwork URLs** are present in this dataset.
- **`external_url`** is constructed deterministically from each record's `track_id` (`https://open.spotify.com/track/{track_id}`).

## Regenerating the Local Catalogue

```bash
python scripts/prepare_dataset.py
```

Pass `--mvp-size 0` to keep all `80,834` cleaned unique tracks in `data/tracks_mvp.parquet`.
