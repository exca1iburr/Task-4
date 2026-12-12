import React from "react";
import { ExternalLink, Trash2 } from "lucide-react";

export function SavedPage({ savedTracks, isLoading, onRemoveSaved }) {
  return (
    <section className="card">
      <div className="section-header">
        <div>
          <h2>Saved Tracks ({savedTracks.length})</h2>
          <p>Tracks bookmarked to your local SQLite library across recommendations.</p>
        </div>
      </div>

      {isLoading ? (
        <div className="empty-state">Loading saved tracks...</div>
      ) : savedTracks.length === 0 ? (
        <div className="empty-state">
          <p>You have not saved any recommendations yet. Use "Save" on any result card to bookmark it here.</p>
        </div>
      ) : (
        <div className="track-list">
          {savedTracks.map((track) => (
            <div key={track.track_id} className="track-row">
              <div className="track-meta">
                <h4>{track.title}</h4>
                <p className="track-sub">
                  {track.artists}
                  {track.album ? ` • ${track.album}` : ""}
                </p>
                <div className="tag-row">
                  {(track.genre_tags || []).map((tag) => (
                    <span key={tag} className="tag-chip">{tag}</span>
                  ))}
                </div>
              </div>

              <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                {track.external_url && (
                  <a
                    href={track.external_url}
                    target="_blank"
                    rel="noreferrer"
                    style={{ display: "inline-flex", alignItems: "center", gap: 5, fontSize: "0.84rem" }}
                  >
                    <span>Spotify</span>
                    <ExternalLink size={13} />
                  </a>
                )}
                <button
                  type="button"
                  className="btn btn-sm btn-ghost"
                  aria-label={`Remove ${track.title} from saved`}
                  onClick={() => onRemoveSaved(track.track_id)}
                >
                  <Trash2 size={14} />
                  <span>Remove</span>
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
