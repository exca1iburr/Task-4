const KEY_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];

export function formatFeatureValue(value, unit) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "N/A";
  }
  const num = Number(value);
  if (unit === "BPM") return `${Math.round(num)} BPM`;
  if (unit === "dB") return `${num.toFixed(1)} dB`;
  return num.toFixed(2);
}

export function formatDuration(durationMs) {
  if (!durationMs || durationMs <= 0) return "";
  const totalSec = Math.round(durationMs / 1000);
  const mins = Math.floor(totalSec / 60);
  const secs = totalSec % 60;
  return `${mins}:${String(secs).padStart(2, "0")}`;
}

export function formatMusicalKey(key, mode) {
  if (key === undefined || key === null || key < 0 || key > 11) return null;
  const pitch = KEY_NAMES[key];
  const scale = mode === 1 ? "Major" : mode === 0 ? "Minor" : "";
  return scale ? `${pitch} ${scale}` : pitch;
}
