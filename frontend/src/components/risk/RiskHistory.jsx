import { useCallback, useEffect, useState } from 'react';
import { Clock, Loader2, RefreshCw } from 'lucide-react';
import { listRiskScores } from '../../services/api';
import {
  formatRiskTimestamp,
  riskCategoryLabel,
  riskCategoryStyle,
  riskErrorMessage,
} from '../../utils/risk';

export default function RiskHistory({ entityType, entityId, refreshKey = 0 }) {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const load = useCallback(async () => {
    if (!entityType || !entityId) {
      setItems([]);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const response = await listRiskScores({
        entity_type: entityType,
        entity_id: entityId,
        include_history: true,
        page_size: 50,
      });
      setItems(response.data?.results || []);
    } catch (err) {
      setError(riskErrorMessage(err, 'Unable to load risk history.'));
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, [entityType, entityId]);

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  if (!entityType || !entityId) return null;

  return (
    <div className="glass-card p-5">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h3 className="section-title flex items-center gap-2">
            <Clock size={18} className="text-cyan-300" />
            Calculation History
          </h3>
          <p className="mt-1 text-sm text-slate-400">
            Past analytical estimates for this record (repeat runs use the same documented formula).
          </p>
        </div>
        <button
          type="button"
          onClick={load}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/70 px-3 py-1.5 text-xs text-slate-300 hover:bg-navy-700 disabled:opacity-50"
        >
          {loading ? <Loader2 size={14} className="animate-spin" /> : <RefreshCw size={14} />}
          Refresh
        </button>
      </div>

      {loading ? (
        <p className="mt-5 flex items-center gap-2 text-xs text-slate-400">
          <Loader2 size={15} className="animate-spin text-cyan-300" />
          Loading calculation history...
        </p>
      ) : error ? (
        <p className="mt-5 text-sm text-rose-300">{error}</p>
      ) : items.length === 0 ? (
        <p className="mt-5 text-sm text-slate-400">No risk assessments recorded for this record yet.</p>
      ) : (
        <div className="mt-5 overflow-x-auto">
          <table className="min-w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-700/60 text-slate-400">
                <th className="px-3 py-2.5 font-medium">Calculated</th>
                <th className="px-3 py-2.5 font-medium">Score</th>
                <th className="px-3 py-2.5 font-medium">Category</th>
                <th className="px-3 py-2.5 font-medium">By</th>
                <th className="px-3 py-2.5 font-medium">Status</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id} className="border-b border-slate-800/80">
                  <td className="px-3 py-2.5 text-slate-300">{formatRiskTimestamp(item.calculated_at)}</td>
                  <td className="px-3 py-2.5 font-mono text-cyan-300">{item.overall_score}/100</td>
                  <td className="px-3 py-2.5">
                    <span className={`inline-flex rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ${riskCategoryStyle(item.risk_category)}`}>
                      {riskCategoryLabel(item.risk_category)}
                    </span>
                  </td>
                  <td className="px-3 py-2.5 text-slate-400">{item.calculated_by_username || '—'}</td>
                  <td className="px-3 py-2.5 text-xs text-slate-400">
                    {item.is_latest ? 'Latest' : 'Previous'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
