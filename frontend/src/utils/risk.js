// Labels, styles and formatting for explainable threat risk assessments.
// Scores are analytical prioritization aids, never confirmed threat verdicts.

export const RISK_DISCLAIMER =
  'Analytical estimate for analyst prioritization only — not a confirmed threat, proof of malicious activity, or real-world identity attribution. Similarity scores, geography and personal identity are not used as risk factors.';

export const RISK_CATEGORY_LABELS = {
  low: 'Low',
  moderate: 'Moderate',
  high: 'High',
  critical: 'Critical',
};

export const RISK_CATEGORY_STYLES = {
  low: 'bg-emerald-500/10 text-emerald-300 ring-emerald-400/25',
  moderate: 'bg-amber-500/10 text-amber-300 ring-amber-400/25',
  high: 'bg-orange-500/10 text-orange-300 ring-orange-400/25',
  critical: 'bg-rose-500/10 text-rose-300 ring-rose-400/25',
};

export const RISK_BAR_STYLES = {
  low: 'bg-emerald-400',
  moderate: 'bg-amber-400',
  high: 'bg-orange-400',
  critical: 'bg-rose-400',
};

export const RISK_FACTOR_LABELS = {
  confidence: 'Record Confidence',
  evidence: 'Evidence Availability & Quality',
  relationships: 'Relationship Confidence & Links',
  recency: 'Activity Recency',
  completeness: 'Data Completeness',
};

export const RISK_ENTITY_LABELS = {
  actor: 'Threat Actor',
  indicator: 'Indicator',
};

export function riskCategoryLabel(category) {
  return RISK_CATEGORY_LABELS[category] || category || 'Unknown';
}

export function riskCategoryStyle(category) {
  return RISK_CATEGORY_STYLES[category] || RISK_CATEGORY_STYLES.low;
}

export function riskBarStyle(category) {
  return RISK_BAR_STYLES[category] || RISK_BAR_STYLES.low;
}

export function formatRiskTimestamp(value) {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleString(undefined, {
    year: 'numeric',
    month: 'short',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function riskErrorMessage(err, fallback) {
  const data = err?.response?.data;
  if (!data) return fallback;
  if (typeof data === 'string') return data;
  const first = Object.values(data)[0];
  if (Array.isArray(first)) return String(first[0]);
  if (typeof first === 'string') return first;
  return data.detail || fallback;
}
