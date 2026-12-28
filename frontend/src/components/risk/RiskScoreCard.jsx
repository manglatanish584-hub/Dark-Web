import { AlertTriangle, FileText, ShieldCheck } from 'lucide-react';
import {
  formatRiskTimestamp,
  riskBarStyle,
  riskCategoryLabel,
  riskCategoryStyle,
} from '../../utils/risk';

export default function RiskScoreCard({ assessment, compact = false }) {
  if (!assessment) return null;

  const {
    entity_label: entityLabel,
    entity_type: entityType,
    overall_score: score,
    risk_category: category,
    factors = [],
    evidence_references: evidence = [],
    missing_data_warnings: warnings = [],
    calculated_at: calculatedAt,
  } = assessment;

  return (
    <div className="glass-card p-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <p className="text-xs uppercase tracking-wider text-slate-400">
            {entityType === 'actor' ? 'Threat Actor' : 'Indicator'} · Analytical Estimate
          </p>
          <h3 className="mt-1 truncate text-lg font-semibold text-slate-100" title={entityLabel}>
            {entityLabel}
          </h3>
          <p className="mt-1 text-xs text-slate-400">
            Calculated {formatRiskTimestamp(calculatedAt)}
          </p>
        </div>
        <div className="flex items-center gap-3">
          <div className="text-right">
            <p className="text-3xl font-semibold text-slate-100">{score}<span className="text-base text-slate-400">/100</span></p>
            <span className={`mt-1 inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-medium ring-1 ${riskCategoryStyle(category)}`}>
              {riskCategoryLabel(category)} Risk
            </span>
          </div>
          <ShieldCheck size={24} className={category === 'critical' || category === 'high' ? 'text-rose-300' : 'text-cyan-300'} />
        </div>
      </div>

      <div className="mt-4 h-2.5 w-full overflow-hidden rounded-full bg-navy-700/80">
        <div
          className={`h-full rounded-full transition-all ${riskBarStyle(category)}`}
          style={{ width: `${Math.max(0, Math.min(100, score))}%` }}
        />
      </div>

      {!compact && factors.length > 0 && (
        <div className="mt-5 space-y-2.5">
          {factors.map((factor) => (
            <div key={factor.key} className="flex items-center gap-3 text-xs">
              <span className="w-44 shrink-0 truncate text-slate-300" title={factor.label}>
                {factor.label}
              </span>
              <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-navy-700/80">
                <div
                  className="h-full rounded-full bg-cyan-400/80"
                  style={{
                    width: `${
                      factor.max_score
                        ? Math.round((factor.score / factor.max_score) * 100)
                        : 0
                    }%`,
                  }}
                />
              </div>
              <span className="w-14 shrink-0 text-right font-mono text-slate-200">
                {factor.score}/{factor.max_score}
              </span>
            </div>
          ))}
        </div>
      )}

      <div className="mt-4 flex flex-wrap gap-3 text-xs text-slate-400">
        <span className="inline-flex items-center gap-1.5">
          <FileText size={14} className="text-cyan-300" />
          {evidence.length} evidence reference{evidence.length === 1 ? '' : 's'}
        </span>
        <span className="inline-flex items-center gap-1.5">
          <AlertTriangle size={14} className={warnings.length ? 'text-amber-300' : 'text-slate-500'} />
          {warnings.length} missing-data warning{warnings.length === 1 ? '' : 's'}
        </span>
      </div>

      <p className="mt-4 rounded-lg border border-cyan-400/20 bg-cyan-400/5 p-3 text-xs text-slate-300">
        {assessment.disclaimer}
      </p>
    </div>
  );
}
