import React from "react";
import { formatFeatureValue } from "../utils/formatters";

const WEIGHT_OPTIONS = [
  { label: "Ignore", value: 0 },
  { label: "Low", value: 0.5 },
  { label: "Normal", value: 1.0 },
  { label: "High", value: 2.0 },
  { label: "Critical", value: 3.0 },
];

export function FeatureControlCard({
  featureKey,
  meta,
  referenceValue,
  targetValue,
  weight,
  onTargetChange,
  onWeightChange,
}) {
  const minBound = Number(meta.min_bound ?? 0);
  const maxBound = Number(meta.max_bound ?? 1);
  const step = Number(meta.step ?? 0.01);
  const span = Math.max(1e-6, maxBound - minBound);

  const refPct = Math.max(0, Math.min(100, ((referenceValue - minBound) / span) * 100));
  const targetPct = Math.max(0, Math.min(100, ((targetValue - minBound) / span) * 100));
  const barLeft = Math.min(refPct, targetPct);
  const barWidth = Math.max(2, Math.abs(targetPct - refPct));

  const delta = targetValue - referenceValue;
  const shiftStep = Math.max(step, Number(meta.observed_std ?? span * 0.15) * 0.75);

  const activeDirection =
    Math.abs(delta) < step * 1.5
      ? "similar"
      : delta > 0
      ? "more"
      : "less";

  const handleDirection = (dir) => {
    if (dir === "similar") {
      onTargetChange(featureKey, referenceValue);
    } else if (dir === "more") {
      onTargetChange(featureKey, Math.min(maxBound, referenceValue + shiftStep));
    } else {
      onTargetChange(featureKey, Math.max(minBound, referenceValue - shiftStep));
    }
  };

  return (
    <div className="feature-card">
      <div className="feature-card-header">
        <div>
          <span className="feature-card-title">{meta.label || featureKey}</span>
          <div className="muted" style={{ fontSize: "0.75rem" }}>
            {meta.description}
          </div>
        </div>
      </div>

      <div className="feature-values" style={{ display: "flex", justifyContent: "space-between", marginTop: 8 }}>
        <span>
          Ref: <strong style={{ color: "var(--accent-info)" }}>{formatFeatureValue(referenceValue, meta.unit)}</strong>
        </span>
        <span>
          Target: <strong style={{ color: "var(--accent-primary)" }}>{formatFeatureValue(targetValue, meta.unit)}</strong>
        </span>
      </div>

      <div className="dual-bar-track" aria-hidden="true">
        <div className="dual-bar-target" style={{ left: `${barLeft}%`, width: `${barWidth}%` }} />
        <div className="dual-bar-ref" style={{ left: `${refPct}%` }} title="Reference Mean" />
      </div>

      <input
        type="range"
        className="slider-input"
        aria-label={`${meta.label || featureKey} target value`}
        min={minBound}
        max={maxBound}
        step={step}
        value={targetValue}
        onChange={(e) => onTargetChange(featureKey, Number(e.target.value))}
      />

      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, marginTop: 10, flexWrap: "wrap" }}>
        <div className="segmented" role="group" aria-label={`${meta.label || featureKey} direction`}>
          <button
            type="button"
            className={activeDirection === "less" ? "active" : ""}
            onClick={() => handleDirection("less")}
          >
            Less
          </button>
          <button
            type="button"
            className={activeDirection === "similar" ? "active" : ""}
            onClick={() => handleDirection("similar")}
          >
            Similar
          </button>
          <button
            type="button"
            className={activeDirection === "more" ? "active" : ""}
            onClick={() => handleDirection("more")}
          >
            More
          </button>
        </div>

        <label style={{ fontSize: "0.78rem", color: "var(--text-secondary)", display: "flex", alignItems: "center", gap: 6 }}>
          Importance:
          <select
            aria-label={`${meta.label || featureKey} importance`}
            value={weight}
            onChange={(e) => onWeightChange(featureKey, Number(e.target.value))}
            style={{
              background: "var(--bg-surface)",
              color: "var(--text-primary)",
              border: "1px solid var(--border-subtle)",
              borderRadius: 6,
              padding: "3px 6px",
              fontSize: "0.78rem",
            }}
          >
            {WEIGHT_OPTIONS.map((opt) => (
              <option key={opt.label} value={opt.value}>
                {opt.label} ({opt.value}x)
              </option>
            ))}
          </select>
        </label>
      </div>
    </div>
  );
}
