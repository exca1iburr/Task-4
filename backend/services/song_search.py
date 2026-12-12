"""Local catalogue search service supporting title/artist matching and disambiguation."""

from __future__ import annotations

from typing import Any

import pandas as pd

from backend.recommender.preprocessing import CatalogueIndex


def search_songs(
    catalogue: CatalogueIndex,
    query: str,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Search the local catalogue by title and artist tokens, ranking exact/prefix hits first."""
    cleaned = " ".join(str(query).strip().lower().split())
    if not cleaned:
        return []

    tokens = cleaned.split(" ")
    df = catalogue.tracks_df
    titles_lower = df["title"].str.lower()
    artists_lower = df["artists"].str.lower()
    combined = titles_lower + " " + artists_lower

    mask = pd.Series(True, index=df.index)
    for tok in tokens:
        mask &= combined.str.contains(tok, regex=False, na=False)

    matched = df.loc[mask]
    if matched.empty:
        return []

    # Score matches: exact title/artist > prefix > substring, tie-broken by popularity
    m_titles = titles_lower.loc[matched.index]
    m_artists = artists_lower.loc[matched.index]
    exact_hit = ((m_titles == cleaned) | (m_artists == cleaned)).astype(int) * 3
    prefix_hit = (m_titles.str.startswith(cleaned) | m_artists.str.startswith(cleaned)).astype(int) * 2
    title_contains = m_titles.str.contains(cleaned, regex=False).astype(int)

    scored = matched.copy()
    scored["_relevance"] = exact_hit + prefix_hit + title_contains
    scored["_pop"] = pd.to_numeric(scored.get("popularity", 0), errors="coerce").fillna(0)
    scored = scored.sort_values(by=["_relevance", "_pop", "title"], ascending=[False, False, True]).head(limit)

    results: list[dict[str, Any]] = []
    for pos_idx in scored.index:
        tid = str(df.at[pos_idx, "track_id"])
        rec = catalogue.get_track_record(tid)
        results.append(
            {
                "track_id": rec["track_id"],
                "title": rec["title"],
                "artists": rec["artists"],
                "primary_artist": rec["primary_artist"],
                "album": rec["album"],
                "genre_tags": rec["genre_tags"],
                "popularity": rec["popularity"],
                "duration_ms": rec["duration_ms"],
                "explicit": rec["explicit"],
                "external_url": rec["external_url"],
            }
        )
    return results
