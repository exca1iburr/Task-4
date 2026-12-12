/**
 * HTTP client for TuneMatch Flask API.
 * Uses Vite's /api proxy in development and honors VITE_API_BASE_URL when set.
 */

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

async function requestJson(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }

  if (!response.ok) {
    const message =
      (payload && payload.error) ||
      `Request failed with status ${response.status}`;
    throw new Error(message);
  }
  return payload;
}

export function getHealth() {
  return requestJson("/api/health");
}

export function getCatalogueInfo() {
  return requestJson("/api/catalogue/info");
}

export function searchSongs(query, limit = 15) {
  const params = new URLSearchParams({ q: query, limit: String(limit) });
  return requestJson(`/api/songs/search?${params.toString()}`);
}

export function analyseTracks(trackIds, externalSeeds = []) {
  return requestJson("/api/analyse", {
    method: "POST",
    body: JSON.stringify({ track_ids: trackIds, external_seeds: externalSeeds }),
  });
}

export function getRecommendations(payload) {
  return requestJson("/api/recommend", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function sendFeedback(trackId, feedback, sessionId = "default") {
  return requestJson("/api/feedback", {
    method: "POST",
    body: JSON.stringify({
      track_id: trackId,
      feedback,
      session_id: sessionId,
    }),
  });
}

export function getFeedbackState(sessionId = "default") {
  const params = new URLSearchParams({ session_id: sessionId });
  return requestJson(`/api/feedback?${params.toString()}`);
}

export function getSavedTracks(sessionId = "default") {
  const params = new URLSearchParams({ session_id: sessionId });
  return requestJson(`/api/saved?${params.toString()}`);
}

export function deleteSavedTrack(trackId, sessionId = "default") {
  const params = new URLSearchParams({ session_id: sessionId });
  return requestJson(`/api/saved/${encodeURIComponent(trackId)}?${params.toString()}`, {
    method: "DELETE",
  });
}
