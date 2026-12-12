import React from "react";
import { RefreshCw, SlidersHorizontal } from "lucide-react";
import { RecommendationCard } from "../components/RecommendationCard";

export function RecommendationsPage({
  result,
  feedbackState,
  hiddenInView,
  isGenerating,
  onFeedback,
  onRegenerate,
  onEditPreferences,
}) {
  const recs = (result.recommendations || []).filter((r) => !hiddenInView.has(r.track_id));
  const byTrack = feedbackState?.by_track || {};
  const savedSet = new Set(feedbackState?.saved_ids || []);

  return (
    <div>
      <section className="card" style={{ marginBottom: 18 }}>
        <div className="section-header" style={{ marginBottom: 8 }}>
          <div>
            <h2>Ranked Recommendations ({recs.length})</h2>
            <p>
              Strategy: <strong>{result.discovery_level}</strong> • Eligible pool:{" "}
              <strong>{(result.total_candidates_after_filters || 0).toLocaleString()}</strong> tracks
              {result.feedback_applied ? " • Session feedback active" : ""}
            </p>
          </div>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 10 }}>
            <button type="button" className="btn btn-sm" onClick={onEditPreferences}>
              <SlidersHorizontal size={14} />
              <span>Adjust Preferences</span>
            </button>
            <button
              type="button"
              className="btn btn-sm btn-primary"
              disabled={isGenerating}
              onClick={onRegenerate}
            >
              <RefreshCw size={14} />
              <span>{isGenerating ? "Refreshing..." : "Regenerate"}</span>
            </button>
          </div>
        </div>

        <p className="muted" style={{ margin: 0, fontSize: "0.82rem" }}>
          Similarity scores reflect weighted feature and genre closeness to your target profile, not an objective probability of preference.
        </p>
      </section>

      {(result.warnings || []).map((warn, idx) => (
        <div key={idx} className="alert alert-warning">
          {warn}
        </div>
      ))}

      {recs.length === 0 ? (
        <div className="card empty-state">
          <p>No recommendations remain visible under your current filters or hidden tracks.</p>
          <button type="button" className="btn btn-primary" onClick={onEditPreferences}>
            Relax Filters or Adjust Targets
          </button>
        </div>
      ) : (
        recs.map((rec) => (
          <RecommendationCard
            key={rec.track_id}
            rec={rec}
            reaction={byTrack[rec.track_id]}
            isSaved={savedSet.has(rec.track_id)}
            onFeedback={onFeedback}
          />
        ))
      )}
    </div>
  );
}
