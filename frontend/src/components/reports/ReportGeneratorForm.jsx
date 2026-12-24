import { useState } from 'react';
import { AlertTriangle, FilePlus2, Loader2, Sparkles, X } from 'lucide-react';
import { generateReport } from '../../services/api';

const REPORT_TYPES = [
  { value: 'entity_summary', label: 'Entity Summary' },
  { value: 'activity_summary', label: 'Activity Summary' },
  { value: 'full_snapshot', label: 'Full Snapshot' },
];

const INITIAL_FORM = {
  title: '',
  report_type: 'entity_summary',
  description: '',
  actor: '',
  indicator: '',
  activity: '',
  evidence: '',
  start_date: '',
  end_date: '',
  top_k: '5',
  min_score: '0.05',
  include_similarity: true,
  include_graph: true,
  include_timeline: true,
  save: true,
};

const fieldClass =
  'w-full rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 text-sm text-slate-100 placeholder-slate-500 outline-none transition-colors focus:border-cyan-400/60 focus:ring-1 focus:ring-cyan-400/30';
const labelClass = 'mb-1.5 block text-xs font-medium text-slate-300';

function formatApiError(error) {
  const data = error?.response?.data;
  if (error?.response?.status === 403) {
    return 'Staff authentication is required to generate reports. Sign in with an authorized staff account.';
  }
  if (data && typeof data === 'object') {
    const details = Object.entries(data)
      .map(([key, value]) => `${key}: ${Array.isArray(value) ? value.join(', ') : value}`)
      .join(' • ');
    if (details) return details;
  }
  return error?.message || 'Unable to generate report.';
}

export default function ReportGeneratorForm({ onGenerated, onCancel }) {
  const [form, setForm] = useState(INITIAL_FORM);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);

  const update = (key, value) =>
    setForm((prev) => ({ ...prev, [key]: value }));

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitting(true);
    setError(null);

    const payload = {
      report_type: form.report_type,
      include_similarity: form.include_similarity,
      include_graph: form.include_graph,
      include_timeline: form.include_timeline,
      save: form.save,
    };
    if (form.title.trim()) payload.title = form.title.trim();
    if (form.description.trim()) payload.description = form.description.trim();
    for (const key of ['actor', 'indicator', 'activity', 'evidence']) {
      if (form[key] !== '') payload[key] = Number(form[key]);
    }
    for (const key of ['start_date', 'end_date']) {
      if (form[key]) payload[key] = form[key];
    }
    payload.top_k = Number(form.top_k);
    payload.min_score = Number(form.min_score);

    try {
      const response = await generateReport(payload);
      onGenerated?.(response.data, Boolean(form.save));
    } catch (err) {
      setError(formatApiError(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="glass-card p-5" aria-label="Generate report">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-700/50 pb-4">
        <div>
          <div className="flex items-center gap-2">
            <FilePlus2 size={18} className="text-cyan-300" />
            <h2 className="section-title">Generate Intelligence Report</h2>
          </div>
          <p className="mt-1 text-sm text-slate-400">
            Composed only from existing fictional/simulated database records. Possible associations are never confirmed attribution.
          </p>
        </div>
        <button
          type="button"
          onClick={onCancel}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/70 bg-navy-900/70 px-3 py-1.5 text-xs font-medium text-slate-300 hover:border-cyan-400/40 hover:text-cyan-300"
        >
          <X size={14} /> Close
        </button>
      </div>

      {error && (
        <div className="mt-4 flex items-start gap-2 rounded-lg border border-rose-400/30 bg-rose-500/10 px-3 py-2.5 text-sm text-rose-200">
          <AlertTriangle size={16} className="mt-0.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <div className="mt-5 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <div>
          <label className={labelClass} htmlFor="report-title">Title (optional)</label>
          <input
            id="report-title"
            className={fieldClass}
            value={form.title}
            onChange={(e) => update('title', e.target.value)}
            maxLength={200}
            placeholder="Auto-generated if left blank"
          />
        </div>
        <div>
          <label className={labelClass} htmlFor="report-type">Report type</label>
          <select
            id="report-type"
            className={fieldClass}
            value={form.report_type}
            onChange={(e) => update('report_type', e.target.value)}
          >
            {REPORT_TYPES.map((option) => (
              <option key={option.value} value={option.value}>{option.label}</option>
            ))}
          </select>
        </div>
        <div>
          <label className={labelClass} htmlFor="report-description">Description (optional)</label>
          <input
            id="report-description"
            className={fieldClass}
            value={form.description}
            onChange={(e) => update('description', e.target.value)}
            maxLength={2000}
            placeholder="Analyst notes or exercise context"
          />
        </div>
      </div>

      <div className="mt-5 rounded-lg border border-slate-700/40 bg-navy-900/40 p-4">
        <p className="text-xs font-semibold uppercase tracking-wider text-cyan-300">
          Optional scope (record IDs)
        </p>
        <p className="mt-1 text-xs text-slate-500">
          Leave blank to summarize all stored records. Only linked existing records are included.
        </p>
        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            ['actor', 'Actor ID'],
            ['indicator', 'Indicator ID'],
            ['activity', 'Activity ID'],
            ['evidence', 'Evidence ID'],
          ].map(([key, label]) => (
            <div key={key}>
              <label className={labelClass} htmlFor={`report-${key}`}>{label}</label>
              <input
                id={`report-${key}`}
                type="number"
                min="1"
                className={fieldClass}
                value={form[key]}
                onChange={(e) => update(key, e.target.value)}
                placeholder="Any"
              />
            </div>
          ))}
        </div>
        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label className={labelClass} htmlFor="report-start-date">Start date</label>
            <input
              id="report-start-date"
              type="date"
              className={fieldClass}
              value={form.start_date}
              onChange={(e) => update('start_date', e.target.value)}
            />
          </div>
          <div>
            <label className={labelClass} htmlFor="report-end-date">End date</label>
            <input
              id="report-end-date"
              type="date"
              className={fieldClass}
              value={form.end_date}
              onChange={(e) => update('end_date', e.target.value)}
            />
          </div>
          <div>
            <label className={labelClass} htmlFor="report-top-k">Similarity results (1-10)</label>
            <input
              id="report-top-k"
              type="number"
              min="1"
              max="10"
              className={fieldClass}
              value={form.top_k}
              onChange={(e) => update('top_k', e.target.value)}
            />
          </div>
          <div>
            <label className={labelClass} htmlFor="report-min-score">Min score (0-1)</label>
            <input
              id="report-min-score"
              type="number"
              min="0"
              max="1"
              step="0.05"
              className={fieldClass}
              value={form.min_score}
              onChange={(e) => update('min_score', e.target.value)}
            />
          </div>
        </div>
      </div>

      <div className="mt-4 flex flex-wrap gap-x-6 gap-y-2 text-sm text-slate-300">
        {[
          ['include_similarity', 'Similarity findings'],
          ['include_graph', 'Graph snapshot'],
          ['include_timeline', 'Timeline snapshot'],
          ['save', 'Save to report library (unchecked = preview only)'],
        ].map(([key, label]) => (
          <label key={key} className="inline-flex cursor-pointer items-center gap-2">
            <input
              type="checkbox"
              checked={form[key]}
              onChange={(e) => update(key, e.target.checked)}
              className="h-4 w-4 rounded border-slate-600 bg-navy-900 text-cyan-400 focus:ring-cyan-400/40"
            />
            <span>{label}</span>
          </label>
        ))}
      </div>

      <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-slate-700/50 pt-4">
        <p className="text-xs text-amber-200/80">
          Non-attribution notice: similarity and graph links require analyst review.
        </p>
        <button
          type="submit"
          disabled={submitting}
          className="inline-flex items-center gap-2 rounded-lg bg-cyan-500/20 px-4 py-2 text-sm font-semibold text-cyan-200 ring-1 ring-cyan-400/40 transition-colors hover:bg-cyan-500/30 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {submitting ? <Loader2 size={16} className="animate-spin" /> : <Sparkles size={16} />}
          {submitting
            ? 'Generating...'
            : form.save
              ? 'Generate & Save Report'
              : 'Generate Preview'}
        </button>
      </div>
    </form>
  );
}
