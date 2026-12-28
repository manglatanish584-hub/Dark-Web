import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Loader2, ShieldCheck } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { getRiskSummary, listRiskScores } from '../../services/api';
import { riskCategoryLabel, riskCategoryStyle } from '../../utils/risk';

export default function RecentRiskAssessments() {
  const { isAuthenticated } = useAuth();
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!isAuthenticated) {
      setItems([]);
      setTotal(0);
      return undefined;
    }
    let active = true;
    setLoading(true);
    Promise.all([
      getRiskSummary(),
      listRiskScores({ page_size: 5 }),
    ])
      .then(([summaryRes, listRes]) => {
        if (!active) return;
        setTotal(summaryRes.data?.total_records ?? 0);
        setItems(listRes.data?.results || []);
      })
      .catch(() => {
        if (!active) return;
        setItems([]);
        setTotal(0);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [isAuthenticated]);

  if (!isAuthenticated) return null;

  return (
    <div className="glass-card p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="section-title flex items-center gap-2">
            <ShieldCheck size={18} className="text-cyan-300" />
            Recent Risk Assessments
          </h2>
          <p className="mt-1 text-sm text-slate-400">
            Analytical estimates for analyst prioritization, not confirmed threats.
          </p>
        </div>
        <Link
          to="/risk-assessment"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-cyan-300 hover:text-cyan-200"
        >
          Open Risk Assessment
          <ArrowRight size={14} />
        </Link>
      </div>

      {loading ? (
        <p className="mt-5 flex items-center gap-2 text-xs text-slate-400">
          <Loader2 size={15} className="animate-spin text-cyan-300" />
          Loading risk assessments...
        </p>
      ) : items.length === 0 ? (
        <p className="mt-5 text-sm text-slate-400">
          No risk assessments yet ({total} assessed records). Use Risk Assessment to calculate one.
        </p>
      ) : (
        <div className="mt-5 space-y-2.5">
          {items.map((item) => (
            <Link
              key={item.id}
              to={item.entity_type === 'actor' ? `/actors/${item.entity_id}` : `/intelligence/${item.entity_id}`}
              className="flex items-center justify-between gap-3 rounded-lg border border-slate-700/50 bg-navy-900/50 px-3 py-2.5 transition-colors hover:border-cyan-400/30"
            >
              <div className="min-w-0">
                <p className="truncate text-sm font-medium text-slate-100">{item.entity_label}</p>
                <p className="text-[11px] text-slate-400">
                  {item.entity_type === 'actor' ? 'Threat Actor' : 'Indicator'} · Analytical estimate
                </p>
              </div>
              <div className="flex shrink-0 items-center gap-2.5">
                <span className="font-mono text-sm text-cyan-300">{item.overall_score}/100</span>
                <span className={`rounded-full px-2 py-0.5 text-[11px] font-medium ring-1 ${riskCategoryStyle(item.risk_category)}`}>
                  {riskCategoryLabel(item.risk_category)}
                </span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
