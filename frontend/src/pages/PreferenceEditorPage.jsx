import React, { useMemo, useState } from "react";
import { ArrowLeft, Compass, ExternalLink, RotateCcw } from "lucide-react";
import { FeatureControlCard } from "../components/FeatureControlCard";
import { formatDuration, formatMusicalKey } from "../utils/formatters";

const DISCOVERY_STRATEGIES = [
  {
    id: "familiar",
    title: "Familiar",
    desc: "Prioritizes closest feature & tag matches, allows up to 2 tracks per artist, and gently favors well-known catalogue entries.",
  },
  {
    id: "balanced",
    title: "Balanced",
    desc: "Balances feature closeness with artist diversity (max 1 track per artist) and light genre variety.",
  },
  {
    id: "exploratory",
    title: "Exploratory",
    desc: "Excludes your reference artists by default and rewards less mainstream, diverse tracks within your steered feature pool.",
  },
];

export function PreferenceEditorPage({
  analysis,
  catalogueInfo,
  targetValues,
  featureWeights,
  tagStates,
  discoveryLevel,
  limit,
  excludeRefArtists,
  excludeExplicit,
  useFeedback,
  isGenerating,
  onTargetChange,
  onWeightChange,
  onTagStateChange,
  onDiscoveryChange,
  onLimitChange,
  onExcludeRefArtistsChange,
  onExcludeExplicitChange,
  onUseFeedbackChange,
  onResetToReference,
  onBack,
  onGenerate,
}) {
  const [tagFilter, setTagFilter] = useState("");

  const referenceMean = analysis.aggregated_profile?.raw_mean || {};
  const referenceTagFreqs = analysis.aggregated_profile?.tag_frequencies || {};
  const featuresMeta = analysis.available_features || {};
  const featureOrder = Object.keys(featuresMeta);

  const visibleTags = useMemo(() => {
    const refTags = Object.keys(referenceTagFreqs);
    const topCatalogueTags = (catalogueInfo?.genres || []).slice(0, 40).map((g) => g.tag);
    const activeModifiedTags = Object.keys(tagStates);
    const merged = Array.from(new Set([...refTags, ...activeModifiedTags, ...topCatalogueTags]));
    const needle = tagFilter.trim().toLowerCase();
    if (!needle) return merged.slice(0, 32);
    return (catalogueInfo?.genres || [])
      .map((g) => g.tag)
      .filter((t) => t.includes(needle))
      .slice(0, 32);
  }, [referenceTagFreqs, catalogueInfo, tagStates, tagFilter]);

  const cycleTagState = (tag) => {
    const current = tagStates[tag] || "neutral";
    const order = ["neutral", "prefer", "keep", "exclude"];
    const next = order[(order.indexOf(current) + 1) % order.length];
    onTagStateChange(tag, next);
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
      <section className="card">
        <div className="section-header">
          <div>
            <h2>Reference Songs & Measured Baseline</h2>
            <p>
              Inspecting real audio descriptors supplied by the dataset. Reference values are shown in{" "}
              <strong style={{ color: "var(--accent-info)" }}>blue</strong>; your steered targets appear in{" "}
              <strong style={{ color: "var(--accent-primary)" }}>amber</strong>.
            </p>
          </div>
          <button type="button" className="btn btn-sm" onClick={onBack}>
            <ArrowLeft size={14} />
            <span>Edit Seeds</span>
          </button>
        </div>

        <div className="track-list" style={{ marginBottom: 14 }}>
          {(analysis.tracks || []).map((track) => {
            const musicalKey = formatMusicalKey(track.key, track.mode);
            return (
              <div key={track.track_id} className="track-row">
                <div className="track-meta">
                  <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                    <h4 style={{ margin: 0 }}>{track.title}</h4>
                    {track.has_audio_features === false && (
                      <span className="badge">MusicBrainz Metadata Only — No Measured Audio Features</span>
                    )}
                  </div>
                  <p className="track-sub">
                    {track.artists}
                    {track.album ? ` • ${track.album}` : ""}
                    {track.duration_ms ? ` • ${formatDuration(track.duration_ms)}` : ""}
                    {musicalKey ? ` • Key: ${musicalKey}` : ""}
                  </p>
                  <div className="tag-row">
                    {(track.genre_tags || []).map((tag) => (
                      <span key={tag} className="tag-chip">{tag}</span>
                    ))}
                  </div>
                </div>
                {track.external_url && (
                  <a
                    href={track.external_url}
                    target="_blank"
                    rel="noreferrer"
                    style={{ display: "inline-flex", alignItems: "center", gap: 5, fontSize: "0.84rem" }}
                  >
                    <span>{track.source === "musicbrainz" ? "MusicBrainz" : "Spotify"}</span>
                    <ExternalLink size={13} />
                  </a>
                )}
              </div>
            );
          })}
        </div>

        {analysis.aggregated_profile?.baseline_note && (
          <div className="alert alert-warning">
            {analysis.aggregated_profile.baseline_note}
          </div>
        )}

        <div className="alert alert-info" style={{ marginBottom: 0 }}>
          Dataset transparency: TuneMatch displays only descriptors present in the catalogue. Subjective mood tags and album artwork are omitted because the dataset does not provide them.
        </div>
      </section>

      <section className="card">
        <div className="section-header">
          <div>
            <h2>1. Steer Numerical Features</h2>
            <p>
              Set <strong>Target</strong> (where you want the music to go) independently from <strong>Importance</strong> (how strongly that feature shapes ranking).
            </p>
          </div>
          <button type="button" className="btn btn-sm" onClick={onResetToReference}>
            <RotateCcw size={14} />
            <span>Reset to Reference</span>
          </button>
        </div>

        <div className="feature-grid">
          {featureOrder.map((feat) => (
            <FeatureControlCard
              key={feat}
              featureKey={feat}
              meta={featuresMeta[feat]}
              referenceValue={Number(referenceMean[feat] ?? 0)}
              targetValue={Number(targetValues[feat] ?? referenceMean[feat] ?? 0)}
              weight={Number(featureWeights[feat] ?? 1.0)}
              onTargetChange={onTargetChange}
              onWeightChange={onWeightChange}
            />
          ))}
        </div>
      </section>

      <section className="card">
        <div className="section-header">
          <div>
            <h2>2. Genre & Style Tag Controls</h2>
            <p>
              Click any tag pill to cycle: <strong>Neutral</strong> →{" "}
              <strong style={{ color: "var(--accent-secondary)" }}>Prefer</strong> →{" "}
              <strong style={{ color: "var(--accent-info)" }}>Keep</strong> →{" "}
              <strong style={{ color: "var(--accent-danger)" }}>Exclude</strong>.
            </p>
          </div>
          <input
            type="text"
            className="text-input"
            style={{ maxWidth: 260 }}
            aria-label="Filter genre tags"
            placeholder="Filter 114 genres..."
            value={tagFilter}
            onChange={(e) => setTagFilter(e.target.value)}
          />
        </div>

        <div className="tag-row">
          {visibleTags.map((tag) => {
            const state = tagStates[tag] || "neutral";
            const refFreq = referenceTagFreqs[tag];
            return (
              <button
                key={tag}
                type="button"
                onClick={() => cycleTagState(tag)}
                className={`tag-chip ${state !== "neutral" ? state : ""}`}
                style={{ cursor: "pointer" }}
                title="Click to cycle Neutral / Prefer / Keep / Exclude"
              >
                <span>{tag}</span>
                {refFreq ? <span className="muted">({Math.round(refFreq * 100)}% seed)</span> : null}
                {state !== "neutral" && <strong>[{state}]</strong>}
              </button>
            );
          })}
        </div>
      </section>

      <section className="card">
        <div className="section-header">
          <div>
            <h2>3. Discovery Strategy & Constraints</h2>
            <p>
              <strong>Ranking strategy</strong> (not a measured musical feature) controlling familiarity vs. exploration.
            </p>
          </div>
        </div>

        <div className="strategy-grid" style={{ marginBottom: 16 }}>
          {DISCOVERY_STRATEGIES.map((strat) => (
            <button
              key={strat.id}
              type="button"
              className={`strategy-card ${discoveryLevel === strat.id ? "active" : ""}`}
              onClick={() => onDiscoveryChange(strat.id)}
            >
              <strong style={{ display: "block", marginBottom: 4 }}>{strat.title}</strong>
              <span style={{ fontSize: "0.82rem", color: "var(--text-secondary)" }}>{strat.desc}</span>
            </button>
          ))}
        </div>

        <div style={{ display: "flex", flexWrap: "wrap", gap: 18, alignItems: "center", justifyContent: "space-between" }}>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 16, fontSize: "0.88rem" }}>
            <label style={{ display: "flex", alignItems: "center", gap: 6, cursor: "pointer" }}>
              <input
                type="checkbox"
                checked={excludeRefArtists}
                onChange={(e) => onExcludeRefArtistsChange(e.target.checked)}
              />
              <span>Exclude reference artists</span>
            </label>

            <label style={{ display: "flex", alignItems: "center", gap: 6, cursor: "pointer" }}>
              <input
                type="checkbox"
                checked={excludeExplicit}
                onChange={(e) => onExcludeExplicitChange(e.target.checked)}
              />
              <span>Exclude explicit tracks</span>
            </label>

            <label style={{ display: "flex", alignItems: "center", gap: 6, cursor: "pointer" }}>
              <input
                type="checkbox"
                checked={useFeedback}
                onChange={(e) => onUseFeedbackChange(e.target.checked)}
              />
              <span>Apply saved likes/dislikes</span>
            </label>

            <label style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <span>Results:</span>
              <select
                aria-label="Recommendation limit"
                value={limit}
                onChange={(e) => onLimitChange(Number(e.target.value))}
                style={{
                  background: "var(--bg-canvas)",
                  color: "var(--text-primary)",
                  border: "1px solid var(--border-subtle)",
                  borderRadius: 6,
                  padding: "4px 8px",
                }}
              >
                {[5, 10, 15, 20].map((n) => (
                  <option key={n} value={n}>{n}</option>
                ))}
              </select>
            </label>
          </div>

          <button
            type="button"
            className="btn btn-primary"
            disabled={isGenerating}
            onClick={onGenerate}
          >
            <Compass size={16} />
            <span>{isGenerating ? "Scoring Catalogue..." : "Generate Recommendations"}</span>
          </button>
        </div>
      </section>
    </div>
  );
}
