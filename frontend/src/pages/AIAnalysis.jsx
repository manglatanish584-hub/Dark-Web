import { useState } from 'react';
import { BrainCircuit, Loader2, Search, ShieldCheck } from 'lucide-react';
import SimilarityResults from '../components/analysis/SimilarityResults';
import { getSimilarities, listActors, listIndicators } from '../services/api';

const ENTITY_TYPES = [
  { value: 'actor', label: 'Threat Actor', fetch: () => listActors({ page_size: 100 }), labelOf: (x) => x.name },
  { value: 'indicator', label: 'Indicator', fetch: () => listIndicators({ page_size: 100 }), labelOf: (x) => x.value },
  { value: 'activity', label: 'Activity', fetch: () => listIndicators({ page_size: 1 }), labelOf: () => '' },
  { value: 'evidence', label: 'Evidence', fetch: () => listIndicators({ page_size: 1 }), labelOf: () => '' },
  { value: 'relationship', label: 'Relationship', fetch: () => listIndicators({ page_size: 1 }), labelOf: () => '' },
];

export default function AIAnalysis() {
  const [mode, setMode] = useState('text');
  const [text, setText] = useState('night-viper phishing domain example');
  const [entityType, setEntityType] = useState('actor');
  const [entityId, setEntityId] = useState('');
  const [options, setOptions] = useState([]);
  const [optionsLoading, setOptionsLoading] = useState(false);
  const [topK, setTopK] = useState(5);
  const [minScore, setMinScore] = useState(0.05);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);

  const loadOptions = async (nextType) => {
    const spec = ENTITY_TYPES.find((e) => e.value === nextType);
    if (!spec || nextType === 'activity' || nextType === 'evidence' || nextType === 'relationship') {
      setOptions([]);
      return;
    }
    setOptionsLoading(true);
    try {
      const res = await spec.fetch();
      setOptions(res.data?.results || []);
    } catch {
      setOptions([]);
    } finally {
      setOptionsLoading(false);
    }
  };

  const changeMode = (nextMode) => {
    setMode(nextMode);
    setError(null);
    setResult(null);
    if (nextMode === 'record' && options.length === 0) loadOptions(entityType);
  };

  const changeEntityType = (nextType) => {
    setEntityType(nextType);
    setEntityId('');
    setOptions([]);
    loadOptions(nextType);
  };

  const run = async (event) => {
    event.preventDefault();
    setError(null);
    setResult(null);
    if (mode === 'text' && !text.trim()) {
      setError('Enter descriptive text to analyze.');
      return;
    }
    if (mode === 'record' && !entityId) {
      setError('Select a record to analyze.');
      return;
    }
    const params = { top_k: Number(topK), min_score: Number(minScore) };
    if (mode === 'text') params.text = text.trim();
    else {
      params.entity_type = entityType;
      params.id = Number(entityId);
    }
    setLoading(true);
    try {
      const res = await getSimilarities(params);
      setResult(res.data);
    } catch (err) {
      const data = err?.response?.data;
      setError(
        typeof data?.detail === 'string'
          ? data.detail
          : 'Unable to run similarity analysis.'
      );
    } finally {
      setLoading(false);
    }
  };

  const spec = ENTITY_TYPES.find((e) => e.value === entityType);

  return (
    <div className="space-y-6">
      <div className="rounded-lg border border-cyan-400/25 bg-cyan-400/5 p-4 text-xs leading-relaxed text-slate-300">
        <div className="flex items-start gap-2.5">
          <ShieldCheck size={18} className="mt-0.5 shrink-0 text-cyan-300" />
          <p>
            <strong className="text-cyan-200">Defensive lexical analysis:</strong> TF-IDF + cosine similarity over
            existing fictional/simulated records suggests possible associations for analyst review. It performs no
            network access and makes no identity, attribution, or deanonymization claims.
          </p>
        </div>
      </div>

      <div className="glass-card p-5">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-cyan-400/10 text-cyan-300 ring-1 ring-cyan-400/20">
            <BrainCircuit size={20} />
          </div>
          <div>
            <h2 className="section-title">AI / ML Similarity Workbench</h2>
            <p className="mt-1 text-sm text-slate-400">
              Query by description or by an existing record to surface explainable lexical matches.
            </p>
          </div>
        </div>

        <form onSubmit={run} className="mt-5 space-y-4">
          <div className="flex flex-wrap gap-2">
            {[
              { value: 'text', label: 'Text Query' },
              { value: 'record', label: 'Existing Record' },
            ].map((item) => (
              <button
                key={item.value}
                type="button"
                onClick={() => changeMode(item.value)}
                className={`rounded-lg px-3 py-1.5 text-xs font-medium ring-1 transition-colors ${
                  mode === item.value
                    ? 'bg-cyan-500/15 text-cyan-200 ring-cyan-400/40'
                    : 'bg-navy-900/60 text-slate-400 ring-slate-700/60 hover:text-slate-200'
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>

          {mode === 'text' ? (
            <label className="block text-xs text-slate-400">
              Descriptive text
              <textarea
                value={text}
                onChange={(e) => setText(e.target.value)}
                rows={3}
                maxLength={1000}
                placeholder="Describe indicators, campaign themes, or simulated actor notes..."
                className="mt-1.5 w-full rounded-lg border border-slate-700/70 bg-navy-900/80 p-3 text-sm text-slate-100 placeholder-slate-500 outline-none focus:border-cyan-400/60"
              />
            </label>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block text-xs text-slate-400">
                Entity type
                <select
                  value={entityType}
                  onChange={(e) => changeEntityType(e.target.value)}
                  className="mt-1.5 w-full rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 text-sm text-slate-200 outline-none focus:border-cyan-400/60"
                >
                  {ENTITY_TYPES.map((entry) => (
                    <option key={entry.value} value={entry.value}>{entry.label}</option>
                  ))}
                </select>
              </label>
              <label className="block text-xs text-slate-400">
                Record
                <select
                  value={entityId}
                  onChange={(e) => setEntityId(e.target.value)}
                  disabled={optionsLoading || options.length === 0}
                  className="mt-1.5 w-full rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 text-sm text-slate-200 outline-none focus:border-cyan-400/60 disabled:opacity-50"
                >
                  <option value="">
                    {optionsLoading
                      ? 'Loading records...'
                      : options.length === 0
                        ? 'No selectable records for this type'
                        : 'Select a record...'}
                  </option>
                  {options.map((opt) => (
                    <option key={opt.id} value={opt.id}>{spec?.labelOf(opt) || `#${opt.id}`}</option>
                  ))}
                </select>
              </label>
            </div>
          )}

          <div className="flex flex-wrap items-end gap-4">
            <label className="block text-xs text-slate-400">
              Max results (1-10)
              <input
                type="number"
                min="1"
                max="10"
                value={topK}
                onChange={(e) => setTopK(e.target.value)}
                className="mt-1.5 w-28 rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 text-sm text-slate-200 outline-none focus:border-cyan-400/60"
              />
            </label>
            <label className="block text-xs text-slate-400">
              Minimum score (0-1)
              <input
                type="number"
                min="0"
                max="1"
                step="0.01"
                value={minScore}
                onChange={(e) => setMinScore(e.target.value)}
                className="mt-1.5 w-32 rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 text-sm text-slate-200 outline-none focus:border-cyan-400/60"
              />
            </label>
            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center gap-2 rounded-lg bg-cyan-500 px-4 py-2 text-sm font-medium text-navy-950 hover:bg-cyan-400 disabled:opacity-50"
            >
              {loading ? <Loader2 size={15} className="animate-spin" /> : <Search size={15} />}
              {loading ? 'Analyzing...' : 'Run Similarity Analysis'}
            </button>
          </div>
        </form>

        {error && <p className="mt-4 text-sm text-rose-300">{error}</p>}
        <SimilarityResults result={result} />
      </div>
    </div>
  );
}
