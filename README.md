# TuneMatch — User-Steerable Music Recommendation System

TuneMatch is a content-based music recommendation application where reference songs define your starting point, and explicit musical controls define where you want to go next. Instead of treating liked songs as a fixed template, TuneMatch lets you inspect real catalogue features, independently adjust target values and feature importance weights, filter or prioritize genre tags, select a discovery strategy, and inspect truthful per-track explanations.

## Key Capabilities

- **Multi-seed reference input:** Search a local catalogue by title and/or artist, disambiguate matching tracks, and combine one or multiple reference tracks into a baseline profile.
- **Transparent feature inspection:** Displays only real features present in the dataset (`tempo`, `energy`, `danceability`, `acousticness`, `instrumentalness`, `valence`, `loudness`, `speechiness`, `liveness`, discrete `key`/`mode`/`time_signature`, and `genre_tags`). Subjective mood tags and album artwork are omitted because the dataset does not provide them.
- **Separate Target vs. Importance controls:** Shift individual features using quick direction buttons (`Less`, `Similar`, `More`) or precise native-unit sliders while independently weighting each feature (`0x` Ignore to `3x` Critical).
- **Genre & Discovery Strategy steering:** Cycle tags between `Neutral`, `Prefer`, `Keep`, and `Exclude`, and choose between `Familiar`, `Balanced`, and `Exploratory` ranking strategies (which control artist repetition caps, reference-artist exclusion, and novelty/popularity trade-offs without fabricating audio features).
- **Truthful explanations:** Every recommendation includes a system similarity score (`0–100%`, explicitly a relative similarity metric rather than a preference probability), a text summary grounded in real feature deltas, and an expandable per-feature comparison table.
- **SQLite feedback persistence:** Like, dislike, hide, or save recommendations locally; dislikes and hidden tracks are excluded from future results, and liked tracks gently influence subsequent scoring.

## Project Structure

```text
├── backend/
│   ├── app.py                   # Flask app factory & JSON error handlers
│   ├── config.py                # Catalogue, SQLite, and CORS configuration
│   ├── database/
│   │   ├── schema.sql           # SQLite tables: tracks, feedback, saved_tracks
│   │   └── db.py                # Feedback & saved-track persistence helpers
│   ├── recommender/
│   │   ├── preprocessing.py     # Catalogue loading, imputation, StandardScaler
│   │   ├── profile_builder.py   # Reference aggregation & validated target profiles
│   │   ├── similarity.py        # Weighted Euclidean distance & weighted Jaccard
│   │   ├── ranking.py           # Filtering, discovery strategies, diversity reranking
│   │   └── explanations.py      # Value-grounded explanations & feature breakdowns
│   ├── routes/                  # /api/songs, /api/analyse, /api/recommend, /api/feedback, /api/saved
│   ├── services/                # Local catalogue search & metadata capability services
│   └── tests/                   # pytest unit and integration suite
├── frontend/                    # React + Vite frontend & Vitest tests
├── scripts/
│   └── prepare_dataset.py       # Reproducible dataset download, inspection & cleaning
├── data/
│   ├── README.md                # Dataset provenance, schema, and licensing notes
│   ├── feature_metadata.json    # Documented feature bounds & observed distributions
│   └── sample_tracks.csv        # 600-track stratified starter sample
└── docs/
    └── architecture.md          # System architecture and algorithm notes
```

## Setup & Running Locally

### 1. Python Backend

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

*(Optional — generate the 80,834-track local Parquet catalogue; otherwise the backend automatically falls back to `data/sample_tracks.csv`)*:

```bash
python scripts/prepare_dataset.py
```

Start the Flask API server:

```bash
python -m backend.app
```

The API runs on `http://127.0.0.1:5000` (check `http://127.0.0.1:5000/api/health`).

### 2. React Frontend

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api/*` requests to `http://127.0.0.1:5000`.

## Running Tests

Backend (`pytest`):

```bash
python -m pytest -v
```

Frontend (`vitest` & production build check):

```bash
cd frontend
npm test
npm run build
```

## Algorithm & Limitations

1. **Standardized Weighted Euclidean Distance:** All continuous features are standardized with a single `StandardScaler` fitted on the catalogue (`Raw` target values are transformed using the same fitted scaler). Candidate distance is:
   `distance(x, t) = sqrt(sum(w_i * (x_i - t_i)^2) / sum(w_i))`, converted via `1 / (1 + distance)`.
2. **Weighted Jaccard Tag Similarity:** Reference genre tag frequencies and explicit `kept`/`preferred` tags are compared against candidate tags via weighted Jaccard and blended with numerical similarity (`alpha = 0.75`, `beta = 0.25` by default).
3. **Limitations:**
   - The catalogue (`maharshipandya/spotify-tracks-dataset`, ODbL) reflects Spotify audio descriptors at collection time and does not include every song ever released, mood annotations, or artist-relationship graphs.
   - Similarity scores measure closeness in descriptor space and should not be interpreted as guaranteed subjective preference.

## Attribution & Licensing

- Dataset: [`maharshipandya/spotify-tracks-dataset`](https://huggingface.co/datasets/maharshipandya/spotify-tracks-dataset) (ODbL). See [data/README.md](data/README.md) for full details.
- No paid APIs, Spotify OAuth tokens, or copyrighted audio files are required or distributed.
