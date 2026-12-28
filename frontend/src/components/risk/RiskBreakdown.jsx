import { AlertTriangle, BookOpen, FileText, Info } from 'lucide-react';
import {
  RISK_FACTOR_LABELS,
  RISK_DISCLAIMER,
  riskBarStyle,
} from '../../utils/risk';

export default function RiskBreakdown({ assessment }) {
  if (!assessment) return null;

  const {
    factors = [],
    evidence_references: evidence = [],
    missing_data_warnings: warnings = [],
    formula_version: formulaVersion,
    factor_max_total: maxTotal,
    overall_score: score,
    risk_category: category,
  } = assessment;

  return (
    <div className="glass-card p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="section-title">Score Breakdown & Explainability</h3>
          <p className="mt-1 text-sm text-slate-400">
            Factor maximums sum to {maxTotal ?? 100} points · Formula v{formulaVersion || '1.0'} · Total {score}/100
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 text-xs text-slate-400">
          <BookOpen size={14} className="text-cyan-300" />
          Documented weights
        </span>
      </div>

      <div className="mt-5 space-y-4">
        {factors.map((factor) => {
          const pct = factor.max_score
            ? Math.round((factor.score / factor.max_score) * 100)
            : 0;
          return (
            <div
              key={factor.key}
              className="rounded-lg border border-slate-700/50 bg-navy-900/50 p-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="text-sm font-medium text-slate-100">
                    {RISK_FACTOR_LABELS[factor.key] || factor.label}
                  </p>
                  <p className="text-[11px] text-slate-500">Source: {factor.source}</p>
                </div>
                <span className="font-mono text-sm font-semibold text-cyan-300">
                  {factor.score}/{factor.max_score}
                </span>
              </div>
              <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-navy-700/80">
                <div
                  className={`h-full rounded-full ${riskBarStyle(category)}`}
                  style={{ width: `${Math.max(0, Math.min(100, pct))}%` }}
                />
              </div>
              <p className="mt-3 text-xs leading-relaxed text-slate-300">
                {factor.explanation}
              </p>
            </div>
          );
        })}
      </div>

      <div className="mt-6 grid gap-5 lg:grid-cols-2">
        <div>
          <h4 className="flex items-center gap-2 text-sm font-medium text-slate-200">
            <FileText size={16} className="text-cyan-300" />
            Available Evidence References ({evidence.length})
          </h4>
          {evidence.length === 0 ? (
            <p className="mt-3 rounded-lg border border-slate-700/50 bg-navy-900/40 p-3 text-xs text-slate-400">
              No linked public/simulated evidence references. This is a data gap, not evidence of high risk.
            </p>
          ) : (
            <ul className="mt-3 space-y-2">
              {evidence.map((item) => (
                <li
                  key={item.id}
                  className="rounded-lg border border-slate-700/50 bg-navy-900/40 p-3 text-xs"
                >
                  <p className="font-medium text-slate-100">{item.title}</p>
                  <p className="mt-1 text-slate-400">
                    {item.source_name} · {item.data_classification}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div>
          <h4 className="flex items-center gap-2 text-sm font-medium text-slate-200">
            <AlertTriangle size={16} className="text-amber-300" />
            Missing Information Warnings ({warnings.length})
          </h4>
          {warnings.length === 0 ? (
            <p className="mt-3 rounded-lg border border-slate-700/50 bg-navy-900/40 p-3 text-xs text-slate-400">
              No missing-data warnings for this assessment.
            </p>
          ) : (
            <ul className="mt-3 space-y-2">
              {warnings.map((warning, index) => (
                <li
                  key={`${index}-${warning}`}
                  className="rounded-lg border border-amber-400/20 bg-amber-400/5 p-3 text-xs text-amber-200"
                >
                  {warning}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      <div className="mt-6 flex items-start gap-2 rounded-lg border border-cyan-400/20 bg-cyan-400/5 p-3 text-xs text-slate-300">
        <Info size={16} className="mt-0.5 shrink-0 text-cyan-300" />
        <p>{assessment.disclaimer || RISK_DISCLAIMER}</p>
      </div>
    </div>
  );
}
