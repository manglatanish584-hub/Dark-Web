import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Calculator, Loader2 } from 'lucide-react';
import RiskBreakdown from '../components/risk/RiskBreakdown';
import RiskHistory from '../components/risk/RiskHistory';
import RiskScoreCard from '../components/risk/RiskScoreCard';
import SimilarityPanel from '../components/analysis/SimilarityPanel';
import RelatedRecordsPanel from '../components/analysis/RelatedRecordsPanel';
import {
  calculateRiskScore,
  getActor,
  listRiskScores,
} from '../services/api';
import { riskErrorMessage } from '../utils/risk';

export default function ActorDetails() {
  const { id } = useParams();
  const [actor, setActor] = useState(null);
  const [assessment, setAssessment] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [calculating, setCalculating] = useState(false);
  const [calcError, setCalcError] = useState(null);
  const [historyKey, setHistoryKey] = useState(0);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [actorRes, riskRes] = await Promise.all([
        getActor(id),
        listRiskScores({ entity_type: 'actor', entity_id: id, page_size: 1 }),
      ]);
      setActor(actorRes.data);
      setAssessment(riskRes.data?.results?.[0] || null);
    } catch (err) {
      setError(riskErrorMessage(err, 'Unable to load threat actor details.'));
      setActor(null);
      setAssessment(null);
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  const handleCalculate = async () => {
    setCalculating(true);
    setCalcError(null);
    try {
      const response = await calculateRiskScore({
        entity_type: 'actor',
        entity_id: Number(id),
      });
      setAssessment(response.data);
      setHistoryKey((value) => value + 1);
    } catch (err) {
      setCalcError(riskErrorMessage(err, 'Unable to calculate risk score.'));
    } finally {
      setCalculating(false);
    }
  };

  if (loading) {
    return (
      <div className="glass-card flex items-center gap-2 p-8 text-sm text-slate-400">
        <Loader2 size={16} className="animate-spin text-cyan-300" />
        Loading threat actor details...
      </div>
    );
  }

  if (error || !actor) {
    return (
      <div className="glass-card p-6">
        <p className="text-sm text-rose-300">{error || 'Threat actor not found.'}</p>
        <Link to="/actors" className="mt-4 inline-flex items-center gap-1.5 text-xs text-cyan-300 hover:text-cyan-200">
          <ArrowLeft size={14} /> Back to Threat Actors
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <Link to="/actors" className="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-cyan-300">
        <ArrowLeft size={14} /> Back to Threat Actors
      </Link>

      <div className="glass-card p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-xs uppercase tracking-wider text-slate-400">
              Threat Actor · ID #{actor.id}
            </p>
            <h2 className="mt-1 text-xl font-semibold text-slate-100">{actor.name}</h2>
            <p className="mt-2 text-sm text-slate-300">
              {actor.description || 'No description recorded.'}
            </p>
          </div>
          <div className="rounded-lg border border-slate-700/60 bg-navy-900/50 px-3 py-2 text-xs text-slate-300">
            Record confidence: <span className="font-medium text-cyan-300">{actor.confidence_level || '—'}</span>
          </div>
        </div>
        <dl className="mt-5 grid gap-4 border-t border-slate-700/50 pt-4 text-sm sm:grid-cols-2">
          <div>
            <dt className="text-xs text-slate-400">Aliases</dt>
            <dd className="mt-1 text-slate-200">{actor.aliases || '—'}</dd>
          </div>
          <div>
            <dt className="text-xs text-slate-400">Record added</dt>
            <dd className="mt-1 text-slate-200">{actor.created_at ? new Date(actor.created_at).toLocaleDateString() : '—'}</dd>
          </div>
        </dl>
        <p className="mt-4 text-xs text-slate-500">
          Record confidence describes confidence in this record, never proof of real-world identity.
        </p>
      </div>

      <div className="glass-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="section-title">Risk Assessment</h3>
            <p className="mt-1 text-sm text-slate-400">
              Explainable analytical estimate based on existing linked records.
            </p>
          </div>
          <button
            type="button"
            onClick={handleCalculate}
            disabled={calculating}
            className="inline-flex items-center gap-2 rounded-lg bg-cyan-500 px-3.5 py-2 text-xs font-medium text-navy-950 hover:bg-cyan-400 disabled:opacity-50"
          >
            {calculating ? <Loader2 size={14} className="animate-spin" /> : <Calculator size={14} />}
            Calculate Risk
          </button>
        </div>
        {calcError && <p className="mt-3 text-xs text-rose-300">{calcError}</p>}
      </div>

      {assessment ? (
        <>
          <RiskScoreCard assessment={assessment} />
          <RiskBreakdown assessment={assessment} />
          <RiskHistory entityType="actor" entityId={id} refreshKey={historyKey} />
        </>
      ) : (
        <div className="glass-card p-5 text-sm text-slate-400">
          No risk assessment available for this actor yet. Use <span className="text-cyan-300">Calculate Risk</span> above or open the{' '}
          <Link to="/risk-assessment" className="text-cyan-300 hover:text-cyan-200">Risk Assessment</Link> dashboard.
        </div>
      )}

      <RelatedRecordsPanel entityType="actor" entityId={Number(id)} />

      <SimilarityPanel entityType="actor" entityId={Number(id)} />
    </div>
  );
}
