import { useCallback, useEffect, useState } from 'react';
import { AlertTriangle, History, Loader2, RefreshCw } from 'lucide-react';
import { getCaseActivity } from '../../services/api';
import {
  CASE_ACTIVITY_LABELS,
  errorMessage,
  extractResults,
  formatCaseDate,
} from '../../utils/cases';

export default function CaseActivity({ caseId }) {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadActivity = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await getCaseActivity(caseId, { page_size: 100 });
      setItems(extractResults(response.data));
    } catch (err) {
      setError(errorMessage(err, 'Unable to load case activity.'));
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, [caseId]);

  useEffect(() => {
    loadActivity();
  }, [loadActivity]);

  return (
    <section className="glass-card overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-700/50 px-5 py-4">
        <div className="flex items-center gap-2">
          <History size={18} className="text-cyan-300" />
          <h3 className="section-title">Activity History</h3>
          <span className="rounded-full bg-cyan-400/10 px-2 py-0.5 font-mono text-xs text-cyan-200">
            {loading ? '—' : items.length}
          </span>
        </div>
        <button
          type="button"
          onClick={loadActivity}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/70 bg-navy-900/80 px-2.5 py-1.5 text-xs text-slate-300 hover:border-cyan-400/40 hover:text-cyan-300 disabled:opacity-50"
        >
          <RefreshCw size={13} className={loading ? 'animate-spin' : ''} /> Refresh
        </button>
      </div>

      <div className="p-5">
        {loading ? (
          <div className="flex items-center gap-2 py-5 text-xs text-slate-400">
            <Loader2 size={15} className="animate-spin text-cyan-300" /> Loading activity...
          </div>
        ) : error ? (
          <div className="flex flex-col items-start gap-2 rounded-lg border border-rose-400/30 bg-rose-500/10 px-3 py-4 text-xs text-rose-200">
            <span className="flex items-center gap-1.5 font-medium">
              <AlertTriangle size={14} /> Unable to load activity history
            </span>
            <span>{error}</span>
            <button
              type="button"
              onClick={loadActivity}
              className="rounded border border-rose-400/30 px-2 py-1 hover:bg-rose-500/15"
            >
              Retry
            </button>
          </div>
        ) : !items.length ? (
          <p className="py-4 text-center text-xs text-slate-500">
            No recorded case activity yet.
          </p>
        ) : (
          <ol className="space-y-3 border-l border-slate-700/60 pl-4">
            {items.map((item) => (
              <li key={item.id} className="relative">
                <span className="absolute -left-[21px] top-1.5 h-2.5 w-2.5 rounded-full bg-cyan-400 ring-2 ring-navy-950" />
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-cyan-200">
                    {CASE_ACTIVITY_LABELS[item.action] || item.action}
                  </span>
                  <span className="font-mono text-[11px] text-slate-500">
                    {formatCaseDate(item.timestamp)}
                  </span>
                </div>
                {item.description && (
                  <p className="mt-1 text-xs text-slate-300">{item.description}</p>
                )}
                <p className="mt-1 text-[11px] text-slate-500">
                  by {item.performed_by_username || 'system'}
                </p>
              </li>
            ))}
          </ol>
        )}
      </div>
    </section>
  );
}
