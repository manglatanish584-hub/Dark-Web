import { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { ArrowRight, BriefcaseBusiness, Loader2 } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { getCaseSummary } from '../../services/api';
import {
  CASE_PRIORITY_LABELS,
  CASE_PRIORITY_STYLES,
  CASE_STATUS_LABELS,
} from '../../utils/cases';

export default function RecentInvestigations() {
  const location = useLocation();
  const { loading: authLoading, isAuthenticated } = useAuth();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (authLoading) return undefined;
    if (!isAuthenticated) {
      setItems([]);
      setError('Sign in with an authorized account to view investigation cases.');
      setLoading(false);
      return undefined;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);
    getCaseSummary()
      .then((response) => {
        if (!cancelled) setItems(response.data?.recently_updated || []);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err?.response?.status === 403
              ? 'Sign in with an authorized account to view investigation cases.'
              : err?.message || 'Unable to load recent investigations.'
          );
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [authLoading, isAuthenticated]);

  return (
    <section className="glass-card p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <BriefcaseBusiness size={18} className="text-cyan-300" />
          <h2 className="section-title">Recent Investigations</h2>
        </div>
        <Link
          to="/cases"
          className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-400/30 bg-cyan-500/10 px-3 py-1.5 text-xs font-medium text-cyan-200 transition-colors hover:bg-cyan-500/20"
        >
          Open Investigations <ArrowRight size={13} />
        </Link>
      </div>

      <div className="mt-4">
        {loading ? (
          <div className="flex items-center gap-2 py-4 text-xs text-slate-400">
            <Loader2 size={14} className="animate-spin text-cyan-300" /> Loading recent investigations...
          </div>
        ) : error ? (
          <div className="flex flex-wrap items-center gap-2 py-2 text-xs text-slate-400">
            <span>{error}</span>
            <Link
              to="/login"
              state={{ from: location }}
              className="font-medium text-cyan-300 hover:text-cyan-200"
            >
              Sign in
            </Link>
          </div>
        ) : !items.length ? (
          <p className="py-2 text-xs text-slate-400">
            No investigation cases yet. Create one from the Investigations page.
          </p>
        ) : (
          <ul className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
            {items.map((item) => (
              <li key={item.id}>
                <Link
                  to={`/cases/${item.id}`}
                  className="block rounded-lg border border-slate-700/50 bg-navy-900/50 p-3 transition-colors hover:border-cyan-400/40"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono text-[11px] text-cyan-300">{item.case_id}</span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-medium ring-1 ${
                        CASE_PRIORITY_STYLES[item.priority] || CASE_PRIORITY_STYLES.medium
                      }`}
                    >
                      {CASE_PRIORITY_LABELS[item.priority] || item.priority}
                    </span>
                  </div>
                  <p className="mt-1 truncate text-xs font-medium text-slate-200" title={item.title}>
                    {item.title}
                  </p>
                  <p className="mt-1 text-[11px] text-slate-500">
                    {CASE_STATUS_LABELS[item.status] || item.status} •{' '}
                    {String(item.updated_at || '').slice(0, 10)}
                  </p>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
