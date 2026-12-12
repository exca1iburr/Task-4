"""External metadata fallback via the free MusicBrainz WS/2 API.

MusicBrainz provides verified recording titles, artist credits, release names,
and community genre/style tags without requiring paid API keys. It does NOT
provide numerical audio features (tempo, energy, acousticness, etc.), and this
service never fabricates missing audio measurements.
"""

from __future__ import annotations

from typing import Any

import requests

MUSICBRAINZ_BASE_URL = "https://musicbrainz.org/ws/2"
USER_AGENT = "TuneMatch/0.1 (user-steerable-music-recommender; local-project)"


def _format_artist_credits(credits: list[dict[str, Any]] | None) -> tuple[str, str]:
    if not credits:
        return "Unknown Artist", "Unknown Artist"
    parts: list[str] = []
    primary = ""
    for idx, credit in enumerate(credits):
        name = str(credit.get("name") or credit.get("artist", {}).get("name") or "").strip()
        joinphrase = str(credit.get("joinphrase") or "")
        if idx == 0 and name:
            primary = name
        if name:
            parts.append(name + joinphrase)
    combined = "".join(parts).strip() or "Unknown Artist"
    return combined, (primary or combined)


def _extract_tags(payload: dict[str, Any], limit: int = 8) -> list[str]:
    raw_items: list[tuple[int, str]] = []
    for key in ("genres", "tags"):
        for item in payload.get(key) or []:
            name = str(item.get("name", "")).strip().lower()
            count = int(item.get("count", 0) or 0)
            if name and count >= 0:
                raw_items.append((count, name))

    # Deduplicate keeping highest community count
    best: dict[str, int] = {}
    for count, name in raw_items:
        best[name] = max(best.get(name, -1), count)

    ordered = sorted(best.items(), key=lambda kv: (-kv[1], kv[0]))
    return [name for name, _ in ordered[:limit]]


def _parse_recording(rec: dict[str, Any]) -> dict[str, Any] | None:
    mbid = str(rec.get("id", "")).strip()
    title = str(rec.get("title", "")).strip()
    if not mbid or not title:
        return None

    artists, primary_artist = _format_artist_credits(rec.get("artist-credit"))
    releases = rec.get("releases") or []
    album = str(releases[0].get("title", "")).strip() if releases else ""
    length = rec.get("length")
    duration_ms = int(length) if isinstance(length, (int, float)) and length > 0 else None

    return {
        "track_id": f"mb:{mbid}",
        "mbid": mbid,
        "source": "musicbrainz",
        "has_audio_features": False,
        "title": title,
        "artists": artists,
        "primary_artist": primary_artist,
        "album": album,
        "genre_tags": _extract_tags(rec),
        "popularity": None,
        "duration_ms": duration_ms,
        "explicit": False,
        "external_url": f"https://musicbrainz.org/recording/{mbid}",
        "features": {},
    }


def search_musicbrainz_recordings(
    query: str,
    limit: int = 8,
    timeout: float = 5.0,
) -> list[dict[str, Any]]:
    """Search MusicBrainz recordings by free-text query and deduplicate title+artist hits."""
    cleaned = " ".join(str(query).strip().split())
    if not cleaned:
        return []

    response = requests.get(
        f"{MUSICBRAINZ_BASE_URL}/recording",
        params={"query": cleaned, "fmt": "json", "limit": min(max(limit * 2, 10), 25)},
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        timeout=timeout,
    )
    response.raise_for_status()
    payload = response.json()

    results: list[dict[str, Any]] = []
    seen_pairs: set[tuple[str, str]] = set()
    for rec in payload.get("recordings") or []:
        parsed = _parse_recording(rec)
        if not parsed:
            continue
        dedup_key = (parsed["title"].lower(), parsed["primary_artist"].lower())
        if dedup_key in seen_pairs:
            continue
        seen_pairs.add(dedup_key)
        results.append(parsed)
        if len(results) >= limit:
            break
    return results


def enrich_musicbrainz_recording(
    mbid: str,
    existing: dict[str, Any] | None = None,
    timeout: float = 5.0,
) -> dict[str, Any] | None:
    """Fetch full community tags and artist tags for a MusicBrainz recording MBID."""
    clean_id = mbid.removeprefix("mb:").strip()
    if not clean_id:
        return existing

    try:
        resp = requests.get(
            f"{MUSICBRAINZ_BASE_URL}/recording/{clean_id}",
            params={"fmt": "json", "inc": "artist-credits+releases+tags+genres"},
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            timeout=timeout,
        )
        resp.raise_for_status()
        rec_data = resp.json()
    except requests.RequestException:
        return existing

    parsed = _parse_recording(rec_data) or (dict(existing) if existing else None)
    if not parsed:
        return None

    tags = list(parsed.get("genre_tags") or [])
    # If recording lacks direct tags, try primary artist's community genres/tags
    if not tags:
        credits = rec_data.get("artist-credit") or []
        artist_id = credits[0].get("artist", {}).get("id") if credits else None
        if artist_id:
            try:
                art_resp = requests.get(
                    f"{MUSICBRAINZ_BASE_URL}/artist/{artist_id}",
                    params={"fmt": "json", "inc": "tags+genres"},
                    headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
                    timeout=timeout,
                )
                art_resp.raise_for_status()
                tags = _extract_tags(art_resp.json())
            except requests.RequestException:
                pass

    if existing and not tags:
        tags = list(existing.get("genre_tags") or [])

    parsed["genre_tags"] = tags
    return parsed
