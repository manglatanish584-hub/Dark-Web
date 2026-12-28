export const CASE_STATUS_LABELS = {
  open: 'Open',
  in_progress: 'In Progress',
  under_review: 'Under Review',
  closed: 'Closed',
};

export const CASE_PRIORITY_LABELS = {
  low: 'Low',
  medium: 'Medium',
  high: 'High',
  critical: 'Critical',
};

export const CASE_STATUS_STYLES = {
  open: 'bg-cyan-500/10 text-cyan-300 ring-cyan-400/25',
  in_progress: 'bg-blue-500/10 text-blue-300 ring-blue-400/25',
  under_review: 'bg-amber-500/10 text-amber-300 ring-amber-400/25',
  closed: 'bg-slate-500/10 text-slate-300 ring-slate-400/25',
};

export const CASE_PRIORITY_STYLES = {
  low: 'bg-emerald-500/10 text-emerald-300 ring-emerald-400/25',
  medium: 'bg-amber-500/10 text-amber-300 ring-amber-400/25',
  high: 'bg-rose-500/10 text-rose-300 ring-rose-400/25',
  critical: 'bg-red-500/10 text-red-300 ring-red-400/25',
};

export const CASE_ACTIVITY_LABELS = {
  created: 'Case created',
  updated: 'Case updated',
  status_changed: 'Status changed',
  priority_changed: 'Priority changed',
  assigned: 'Assignment changed',
  note_added: 'Note added',
  evidence_added: 'Evidence linked',
  evidence_removed: 'Evidence unlinked',
};

export function formatCaseDate(value) {
  if (!value) return '—';
  return String(value).replace('T', ' ').slice(0, 19);
}

export function formatCaseDateOnly(value) {
  if (!value) return '—';
  return String(value).slice(0, 10);
}

export function errorMessage(error, fallback) {
  const data = error?.response?.data;
  if (typeof data?.detail === 'string') return data.detail;
  if (data && typeof data === 'object') {
    const details = Object.entries(data)
      .map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(', ') : value}`)
      .join(' • ');
    if (details) return details;
  }
  return error?.message || fallback;
}

export function extractResults(payload) {
  if (Array.isArray(payload)) return payload;
  return payload?.results || [];
}

export function extractCount(payload, fallback = 0) {
  if (Array.isArray(payload)) return payload.length;
  return typeof payload?.count === 'number' ? payload.count : fallback;
}
