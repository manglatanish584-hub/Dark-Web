import { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Loader2, Search } from 'lucide-react';
import Badge from '../components/common/Badge';
import ActivityTimeline from '../components/intelligence/ActivityTimeline';
import { useAuth } from '../context/AuthContext';
import { listIndicators, listRiskScores } from '../services/api';
import { riskCategoryLabel, riskCategoryStyle } from '../utils/risk';

const TYPES = ['', 'domain', 'ip', 'url', 'file_hash'];

export default function Intelligence() {
  const { isAuthenticated } = useAuth();
  const [searchParams] = useSearchParams();
  const [records, setRecords] = useState([]);
  const [scores, setScores] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [search, setSearch] = useState(() => searchParams.get('search') || '');
  const [query, setQuery] = useState('');
  const [type, setType] = useState('');
  const [page, setPage] = useState(1);
  const [count, setCount] = useState(0);
  const pageSize = 10;

  useEffect(() => {
    setSearch(searchParams.get('search') || '');
  }, [searchParams]);

  useEffect(() => {
    const t = setTimeout(() => { setPage(1); setQuery(search.trim()); }, 300);
    return () => clearTimeout(t);
  }, [search]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    const params = { page, page_size: pageSize };
    if (query) params.search = query;
    if (type) params.indicator_type = type;
    listIndicators(params)
      .then((response) => {
        if (!active) return;
        const data = response.data;
        setRecords(data?.results || []);
        setCount(data?.count ?? 0);
      })
      .catch((err) => {
        if (!active) return;
        setError(err?.response?.data?.detail || 'Unable to load indicators.');
        setRecords([]);
        setCount(0);
      })
      .finally(() => active && setLoading(false));
    return () => { active = false; };
  }, [page, query, type]);

  useEffect(() => {
    if (!isAuthenticated) { setScores({}); return undefined; }
    let active = true;
    listRiskScores({ entity_type: 'indicator', page_size: 100 })
      .then((response) => {
        if (!active) return;
        const map = {};
        (response.data?.results || []).forEach((item) => { map[item.entity_id] = item; });
        setScores(map);
      })
      .catch(() => { if (active) setScores({}); });
    return () => { active = false; };
  }, [isAuthenticated]);

  const totalPages = Math.max(1, Math.ceil(count / pageSize));

  return (
    <div className="space-y-6">
      <div className="glass-card p-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h2 className="section-title">Intelligence Indicators</h2>
            <p className="mt-1 text-sm text-slate-400">
              Search and review simulated/public indicators. Open a record for details, similarity analysis, and risk assessment.
            </p>
          </div>
          <div className="text-xs text-slate-400">
            Total: <span className="font-medium text-slate-200">{count}</span>
          </div>
        </div>

        <div className="mt-4 flex flex-col gap-3 sm:flex-row">
          <label className="relative flex-1">
            <Search size={15} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search indicator value or description..."
              className="w-full rounded-lg border border-slate-700/70 bg-navy-900/80 py-2 pl-9 pr-3 text-sm text-slate-100 placeholder-slate-500 outline-none focus:border-cyan-400/60"
            />
          </label>
          <select
            value={type}
            onChange={(e) => { setPage(1); setType(e.target.value); }}
            className="rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 text-sm text-slate-200 outline-none focus:border-cyan-400/60"
          >
            {TYPES.map((t) => <option key={t || 'all'} value={t}>{t || 'All types'}</option>)}
          </select>
        </div>

        {loading && (
          <div className="mt-5 flex items-center gap-2 text-sm text-slate-400">
            <Loader2 size={16} className="animate-spin text-cyan-300" /> Loading indicators...
          </div>
        )}
        {!loading && error && <p className="mt-5 text-sm text-rose-300">{error}</p>}
        {!loading && !error && records.length === 0 && (
          <p className="mt-5 text-sm text-slate-400">No indicators match the current search.</p>
        )}
        {!loading && !error && records.length > 0 && (
          <div className="mt-5 overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-700/60 text-slate-400">
                  <th className="px-3 py-3 font-medium">Indicator</th>
                  <th className="px-3 py-3 font-medium">Type</th>
                  <th className="px-3 py-3 font-medium">Confidence</th>
                  <th className="px-3 py-3 font-medium">Risk Estimate</th>
                  <th className="px-3 py-3 font-medium">Details</th>
                </tr>
              </thead>
              <tbody>
                {records.map((item) => {
                  const risk = scores[item.id];
                  return (
                    <tr key={item.id} className="border-b border-slate-800/80">
                      <td className="max-w-[320px] truncate px-3 py-3 font-medium text-slate-100" title={item.value}>
                        {item.value}
                      </td>
                      <td className="px-3 py-3 text-slate-400">{item.indicator_type}</td>
                      <td className="px-3 py-3"><Badge value={item.confidence_level} /></td>
                      <td className="px-3 py-3">
                        {risk ? (
                          <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-medium ring-1 ${riskCategoryStyle(risk.risk_category)}`}>
                            {risk.overall_score}/100 - {riskCategoryLabel(risk.risk_category)}
                          </span>
                        ) : (
                          <span className="text-xs text-slate-500">Not assessed</span>
                        )}
                      </td>
                      <td className="px-3 py-3">
                        <Link to={`/intelligence/${item.id}`} className="text-xs font-medium text-cyan-300 hover:text-cyan-200">
                          View details
                        </Link>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        <div className="mt-4 flex items-center justify-between text-sm text-slate-400">
          <span>Page {page} / {totalPages}</span>
          <div className="flex items-center gap-2">
            <button type="button" disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="btn-secondary px-3 py-1.5 text-xs disabled:opacity-40">Prev</button>
            <button type="button" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)} className="btn-secondary px-3 py-1.5 text-xs disabled:opacity-40">Next</button>
          </div>
        </div>
      </div>

      <ActivityTimeline />
    </div>
  );
}
