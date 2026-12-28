import { useState } from 'react';
import { Loader2, Search } from 'lucide-react';
import { getSimilarities } from '../../services/api';
import SimilarityResults from './SimilarityResults';

export default function SimilarityPanel({ entityType, entityId }) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);

  const run = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getSimilarities({
        entity_type: entityType,
        id: entityId,
        top_k: 5,
        min_score: 0.05,
      });
      setResult(res.data);
    } catch (err) {
      const data = err?.response?.data;
      setError(
        typeof data?.detail === 'string'
          ? data.detail
          : 'Unable to run similarity analysis.'
      );
      setResult(null);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="glass-card p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="section-title">AI/ML Similarity Analysis</h3>
          <p className="mt-1 text-sm text-slate-400">
            TF-IDF lexical similarity suggests possible associations for analyst review. It does not confirm identity or attribution.
          </p>
        </div>
        <button
          type="button"
          onClick={run}
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-lg border border-cyan-400/40 bg-cyan-500/10 px-3.5 py-2 text-xs font-medium text-cyan-200 hover:bg-cyan-500/20 disabled:opacity-50"
        >
          {loading ? <Loader2 size={14} className="animate-spin" /> : <Search size={14} />}
          {loading ? 'Analyzing...' : 'Run Similarity Analysis'}
        </button>
      </div>

      {error && <p className="mt-4 text-sm text-rose-300">{error}</p>}
      <SimilarityResults result={result} />
    </div>
  );
}
