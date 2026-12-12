import React, { useState } from "react";
import { ArrowRight, Plus, Search, Sparkles, Trash2 } from "lucide-react";
import { searchSongs } from "../services/api";
import { formatDuration } from "../utils/formatters";

export function HomePage({
  selectedSeeds,
  onAddSeed,
  onRemoveSeed,
  onContinue,
  catalogueCount,
  isAnalysing,
}) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [externalResults, setExternalResults] = useState([]);
  const [searchMessage, setSearchMessage] = useState("");
  const [searchError, setSearchError] = useState("");
  const [isSearching, setIsSearching] = useState(false);
  const [isLoadingDemo, setIsLoadingDemo] = useState(false);

  const selectedIds = new Set(selectedSeeds.map((s) => s.track_id));

  const handleSearch = async (e) => {
    if (e) e.preventDefault();
    const trimmed = query.trim();
    if (!trimmed) {
      setSearchError("Enter a song title or artist name to search the local catalogue.");
      setResults([]);
      setExternalResults([]);
      setSearchMessage("");
      return;
    }

    setIsSearching(true);
    setSearchError("");
    setSearchMessage("");
    try {
      const data = await searchSongs(trimmed, 20);
      const localHits = data.results || [];
      const extHits = data.external_results || [];
      setResults(localHits);
      setExternalResults(extHits);
      if (localHits.length === 0) {
        setSearchMessage(
          data.message || `No songs matching "${trimmed}" were found in the local catalogue.`
        );
      }
    } catch (err) {
      setSearchError(err.message || "Search failed.");
    } finally {
      setIsSearching(false);
    }
  };

  const handleLoadExampleSeeds = async () => {
    setIsLoadingDemo(true);
    setSearchError("");
    try {
      const [nudeRes, jeffRes] = await Promise.all([
        searchSongs("radiohead nude", 5),
        searchSongs("jeff buckley hallelujah", 5),
      ]);
      const nude = (nudeRes.results || []).find((t) => t.title.toLowerCase() === "nude") || nudeRes.results?.[0];
      const jeff = jeffRes.results?.[0];
      if (nude) onAddSeed(nude);
      if (jeff) onAddSeed(jeff);
      if (!nude && !jeff) {
        setSearchError("Example tracks were not found in the current catalogue.");
      }
    } catch (err) {
      setSearchError(err.message || "Could not load example seeds.");
    } finally {
      setIsLoadingDemo(false);
    }
  };

  return (
    <div className="grid-two">
      <section className="card">
        <div className="section-header">
          <div>
            <h1>Start with songs you already love</h1>
            <p>
              Search the local catalogue{catalogueCount ? ` (${catalogueCount.toLocaleString()} tracks)` : ""}, pick one or more reference tracks, then steer the musical direction you want next.
            </p>
          </div>
          <button
            type="button"
            className="btn btn-sm"
            onClick={handleLoadExampleSeeds}
            disabled={isLoadingDemo}
          >
            <Sparkles size={14} />
            <span>{isLoadingDemo ? "Loading..." : "Load Example Seeds"}</span>
          </button>
        </div>

        <form onSubmit={handleSearch} className="input-row" style={{ marginBottom: 14 }}>
          <input
            type="text"
            className="text-input"
            aria-label="Search songs by title or artist"
            placeholder="Search by song title or artist (e.g. Radiohead Nude, Jeff Buckley)..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <button type="submit" className="btn btn-primary" disabled={isSearching}>
            <Search size={16} />
            <span>{isSearching ? "Searching..." : "Search"}</span>
          </button>
        </form>

        {searchError && <div className="alert alert-error">{searchError}</div>}
        {searchMessage && <div className="alert alert-info">{searchMessage}</div>}

        {results.length > 0 ? (
          <div className="track-list" aria-label="Search results">
            {results.map((track) => {
              const alreadyAdded = selectedIds.has(track.track_id);
              return (
                <div key={track.track_id} className="track-row">
                  <div className="track-meta">
                    <h4>{track.title}</h4>
                    <p className="track-sub">
                      {track.artists}
                      {track.album ? ` • ${track.album}` : ""}
                      {track.duration_ms ? ` • ${formatDuration(track.duration_ms)}` : ""}
                    </p>
                    <div className="tag-row">
                      {(track.genre_tags || []).map((tag) => (
                        <span key={tag} className="tag-chip">{tag}</span>
                      ))}
                    </div>
                  </div>
                  <button
                    type="button"
                    className={`btn btn-sm ${alreadyAdded ? "" : "btn-primary"}`}
                    disabled={alreadyAdded}
                    onClick={() => onAddSeed(track)}
                  >
                    <Plus size={14} />
                    <span>{alreadyAdded ? "Added" : "Add"}</span>
                  </button>
                </div>
              );
            })}
          </div>
        ) : externalResults.length > 0 ? (
          <div className="track-list" aria-label="MusicBrainz fallback results">
            {externalResults.map((track) => {
              const alreadyAdded = selectedIds.has(track.track_id);
              return (
                <div key={track.track_id} className="track-row">
                  <div className="track-meta">
                    <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                      <h4 style={{ margin: 0 }}>{track.title}</h4>
                      <span className="badge" title="Resolved via MusicBrainz; audio sliders will be estimated from tags or steered manually">
                        MusicBrainz Metadata
                      </span>
                    </div>
                    <p className="track-sub">
                      {track.artists}
                      {track.album ? ` • ${track.album}` : ""}
                      {track.duration_ms ? ` • ${formatDuration(track.duration_ms)}` : ""}
                    </p>
                    <div className="tag-row">
                      {(track.genre_tags || []).map((tag) => (
                        <span key={tag} className="tag-chip">{tag}</span>
                      ))}
                    </div>
                  </div>
                  <button
                    type="button"
                    className={`btn btn-sm ${alreadyAdded ? "" : "btn-primary"}`}
                    disabled={alreadyAdded}
                    onClick={() => onAddSeed(track)}
                  >
                    <Plus size={14} />
                    <span>{alreadyAdded ? "Added" : "Add"}</span>
                  </button>
                </div>
              );
            })}
          </div>
        ) : (
          !searchMessage &&
          !searchError && (
            <div className="empty-state">
              <p>Search above to discover ambiguous titles across artists or add multiple reference songs.</p>
            </div>
          )
        )}
      </section>

      <aside className="card" style={{ alignSelf: "start" }}>
        <div className="section-header">
          <div>
            <h2>Reference Songs ({selectedSeeds.length})</h2>
            <p>Your starting point before steering.</p>
          </div>
        </div>

        {selectedSeeds.length === 0 ? (
          <div className="empty-state" style={{ padding: "24px 12px" }}>
            <p>No reference songs selected yet. Add at least one track from search results.</p>
          </div>
        ) : (
          <div className="track-list" style={{ marginBottom: 18 }}>
            {selectedSeeds.map((seed) => (
              <div key={seed.track_id} className="track-row">
                <div className="track-meta">
                  <h4>{seed.title}</h4>
                  <p className="track-sub" style={{ marginBottom: 0 }}>{seed.artists}</p>
                </div>
                <button
                  type="button"
                  className="btn btn-sm btn-ghost"
                  aria-label={`Remove ${seed.title}`}
                  onClick={() => onRemoveSeed(seed.track_id)}
                >
                  <Trash2 size={14} />
                </button>
              </div>
            ))}
          </div>
        )}

        <button
          type="button"
          className="btn btn-primary"
          style={{ width: "100%" }}
          disabled={selectedSeeds.length === 0 || isAnalysing}
          onClick={onContinue}
        >
          <span>{isAnalysing ? "Analysing Features..." : "Analyse & Steer Preferences"}</span>
          <ArrowRight size={16} />
        </button>
      </aside>
    </div>
  );
}
