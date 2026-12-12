import React, { useState } from "react";
import { Bookmark, ChevronDown, ChevronUp, ExternalLink, EyeOff, ThumbsDown, ThumbsUp } from "lucide-react";
import { formatDuration, formatFeatureValue } from "../utils/formatters";

const STATUS_LABELS = {
  shifted_as_requested: { text: "Steered match", color: "var(--accent-primary)" },
  aligned: { text: "Aligned", color: "var(--accent-secondary)" },
  tradeoff: { text: "Trade-off", color: "var(--text-muted)" },
  ignored: { text: "Ignored (0x)", color: "var(--text-muted)" },
};

export function RecommendationCard({
  rec,
  reaction,
  isSaved,
  onFeedback,
}) {
  const [expanded, setExpanded] = useState(false);

  return (
    <article className="rec-card">
      <div className="rec-top">
        <div style={{ flex: "1 1 280px" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 4 }}>
            <span className="badge accent">#{rec.rank}</span>
            <h3 style={{ margin: 0, fontSize: "1.08rem" }}>{rec.title}</h3>
          </div>
          <p className="track-sub">
            {rec.artists}
            {rec.album ? ` • ${rec.album}` : ""}
            {rec.duration_ms ? ` • ${formatDuration(rec.duration_ms)}` : ""}
          </p>

          <div className="tag-row">
            {(rec.genre_tags || []).map((tag) => {
              const isMatched = (rec.matching_tags || []).includes(tag);
              return (
                <span key={tag} className={`tag-chip ${isMatched ? "prefer" : ""}`}>
                  {tag}
                </span>
              );
            })}
          </div>
        </div>

        <div className="score-pill" title="Relative content-based similarity score produced by TuneMatch">
          <strong>{(rec.match_score * 100).toFixed(1)}%</strong>
          <span>System Similarity Score</span>
        </div>
      </div>

      <div className="explanation-box">{rec.explanation}</div>

      <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: 10 }}>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
          <button
            type="button"
            className={`btn btn-sm ${reaction === "like" ? "btn-active-like" : ""}`}
            onClick={() => onFeedback(rec.track_id, reaction === "like" ? "clear" : "like")}
          >
            <ThumbsUp size={14} />
            <span>{reaction === "like" ? "Liked" : "Like"}</span>
          </button>

          <button
            type="button"
            className={`btn btn-sm ${reaction === "dislike" ? "btn-active-dislike" : ""}`}
            onClick={() => onFeedback(rec.track_id, reaction === "dislike" ? "clear" : "dislike")}
          >
            <ThumbsDown size={14} />
            <span>{reaction === "dislike" ? "Disliked" : "Dislike"}</span>
          </button>

          <button
            type="button"
            className={`btn btn-sm ${isSaved ? "btn-active-save" : ""}`}
            onClick={() => onFeedback(rec.track_id, "save")}
            disabled={isSaved}
          >
            <Bookmark size={14} />
            <span>{isSaved ? "Saved" : "Save"}</span>
          </button>

          <button
            type="button"
            className="btn btn-sm btn-ghost"
            onClick={() => onFeedback(rec.track_id, "hide")}
          >
            <EyeOff size={14} />
            <span>Hide</span>
          </button>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          {rec.external_url && (
            <a
              href={rec.external_url}
              target="_blank"
              rel="noreferrer"
              style={{ display: "inline-flex", alignItems: "center", gap: 5, fontSize: "0.84rem" }}
            >
              <span>Open on Spotify</span>
              <ExternalLink size={13} />
            </a>
          )}

          <button
            type="button"
            className="btn btn-sm btn-ghost"
            onClick={() => setExpanded((prev) => !prev)}
          >
            {expanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
            <span>{expanded ? "Hide Breakdown" : "Inspect Features"}</span>
          </button>
        </div>
      </div>

      {expanded && (
        <div style={{ overflowX: "auto", marginTop: 10 }}>
          <table className="breakdown-table">
            <thead>
              <tr>
                <th>Feature</th>
                <th>Candidate</th>
                <th>Target</th>
                <th>Reference</th>
                <th>Weight</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {(rec.feature_breakdown || []).map((row) => {
                const statusInfo = STATUS_LABELS[row.status] || { text: row.status, color: "inherit" };
                return (
                  <tr key={row.feature}>
                    <td>{row.label}</td>
                    <td><strong>{formatFeatureValue(row.candidate_value, row.unit)}</strong></td>
                    <td>{formatFeatureValue(row.target_value, row.unit)}</td>
                    <td className="muted">{formatFeatureValue(row.reference_value, row.unit)}</td>
                    <td>{row.weight}x</td>
                    <td style={{ color: statusInfo.color }}>{statusInfo.text}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </article>
  );
}
