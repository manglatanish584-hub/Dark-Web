import { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  Calculator,
  ChevronLeft,
  ChevronRight,
  Loader2,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  X,
} from 'lucide-react';
import RiskBreakdown from '../components/risk/RiskBreakdown';
import RiskHistory from '../components/risk/RiskHistory';
import RiskScoreCard from '../components/risk/RiskScoreCard';
import StatCard from '../components/common/StatCard';
import {
  calculateRiskScore,
  getRiskSummary,
  listActors,
  listIndicators,
  listRiskScores,
} from '../services/api';
import {
  RISK_CATEGORY_LABELS,
  RISK_DISCLAIMER,
  RISK_ENTITY_LABELS,
  formatRiskTimestamp,
  riskCategoryLabel,
  riskCategoryStyle,
  riskErrorMessage,
} from '../utils/risk';

const PAGE_SIZE = 10;

export default function RiskDashboard() {
  const [summary, setSummary] = useState(null);
  const [items, setItems] = useState([]);
  const [count, setCount] = useState(0);
  const [next, setNext] = useState(null);
  const [previous, setPrevious] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [searchInput, setSearchInput] = useState('');
  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [entityFilter, setEntityFilter] = useState('');
  const [page, setPage] = useState(1);
  const [refreshKey, setRefreshKey] = useState(0);

  const [selected, setSelected] = useState(null);
  const [showModal, setShowModal] = useState(false);
  const [formType, setFormType] = useState('actor');
  const [formEntityId, setFormEntityId] = useState('');
  const [options, setOptions] = useState([]);
  const [optionsLoading, setOptionsLoading] = useState(false);
  const [formError, setFormError] = useState(null);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState(null);

  const loadSummary = useCallback(async () => {
    try {
      const response = await getRiskSummary();
      setSummary(response.data);
    } catch {
      setSummary(null);
    }
  }, []);

  const loadScores = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = { page, page_size: PAGE_SIZE };
      if (search) params.search = search;
      if (categoryFilter) params.category = categoryFilter;
      if (entityFilter) params.entity_type = entityFilter;
      const response = await listRiskScores(params);
      setItems(response.data?.results || []);
      setCount(response.data?.count ?? 0);
      setNext(response.data?.next || null);
      setPrevious(response.data?.previous || null);
    } catch (err) {
      setError(riskErrorMessage(err, 'Unable to load risk assessments.'));
      setItems([]);
      setCount(0);
      setNext(null);
      setPrevious(null);
    } finally {
      setLoading(false);
    }
  }, [page, search, categoryFilter, entityFilter]);

  useEffect(() => {
    loadSummary();
  }, [loadSummary, refreshKey]);

  useEffect(() => {
    loadScores();
  }, [loadScores, refreshKey]);

  // Keep the selected assessment synchronized with refreshed server data.
  useEffect(() => {
    if (!selected) return;
    const updated = items.find((item) => item.id === selected.id);
    if (updated) setSelected(updated);
  }, [items]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!showModal) return undefined;
    let active = true;
    setOptionsLoading(true);
    setFormEntityId('');
    setFormError(null);
    const request = formType === 'actor'
      ? listActors({ page_size: 100 })
      : listIndicators({ page_size: 100 });
    request
      .then((response) => {
        if (active) setOptions(response.data?.results || []);
      })
      .catch((err) => {
        if (active) {
          setOptions([]);
          setFormError(riskErrorMessage(err, 'Unable to load records for calculation.'));
        }
      })
      .finally(() => {
        if (active) setOptionsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [showModal, formType]);

  const openCalculate = () => {
    setNotice(null);
    setShowModal(true);
  };

  const handleCalculate = async (event) => {
    event.preventDefault();
    if (!formEntityId) {
      setFormError('Select a record to assess.');
      return;
    }
    setSaving(true);
    setFormError(null);
    try {
      const response = await calculateRiskScore({
        entity_type: formType,
        entity_id: Number(formEntityId),
      });
      setSelected(response.data);
      setShowModal(false);
      setNotice(
        `Calculated analytical estimate for ${response.data.entity_label}: ${response.data.overall_score}/100 (${riskCategoryLabel(response.data.risk_category)}).`
      );
      setPage(1);
      setRefreshKey((value) => value + 1);
    } catch (err) {
      setFormError(riskErrorMessage(err, 'Unable to calculate risk score.'));
    } finally {
      setSaving(false);
    }
  };

  const applySearch = (event) => {
    event.preventDefault();
    setPage(1);
    setSearch(searchInput.trim());
  };

  const cardData = [
    { title: 'Total Assessed Records', value: summary?.total_records ?? 0, tone: 'cyan' },
    { title: 'Low Risk', value: summary?.low ?? 0, tone: 'blue' },
    { title: 'Moderate Risk', value: summary?.moderate ?? 0, tone: 'amber' },
    { title: 'High Risk', value: summary?.high ?? 0, tone: 'rose' },
    { title: 'Critical Risk', value: summary?.critical ?? 0, tone: 'rose' },
  ];

  return (
    <div className="space-y-6">
      <div className="rounded-lg border border-cyan-400/25 bg-cyan-400/5 p-4 text-xs leading-relaxed text-slate-300">
        <div className="flex items-start gap-2.5">
          <ShieldCheck size={18} className="mt-0.5 shrink-0 text-cyan-300" />
          <p><strong className="text-cyan-200">Explainable prioritization aid:</strong> {RISK_DISCLAIMER}</p>
        </div>
      </div>

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        {cardData.map((item) => (
          <StatCard key={item.title} title={item.title} value={item.value} tone={item.tone} />
        ))}
      </section>

      {notice && (
        <div className="flex items-center justify-between gap-3 rounded-lg border border-emerald-400/25 bg-emerald-400/5 px-4 py-3 text-sm text-emerald-200">
          <span>{notice}</span>
          <button type="button" onClick={() => setNotice(null)} aria-label="Dismiss notice">
            <X size={16} />
          </button>
        </div>
      )}

      <div className="glass-card p-5">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h2 className="section-title">Risk Assessment Records</h2>
            <p className="mt-1 text-sm text-slate-400">
              Select an assessment to inspect its documented factor breakdown, evidence and warnings.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={openCalculate}
              className="inline-flex items-center gap-2 rounded-lg bg-cyan-500 px-4 py-2 text-sm font-medium text-navy-950 hover:bg-cyan-400"
            >
              <Calculator size={16} />
              Calculate Risk
            </button>
            <button
              type="button"
              onClick={() => setRefreshKey((value) => value + 1)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/70 px-3 py-2 text-xs text-slate-300 hover:bg-navy-700"
            >
              <RefreshCw size={14} />
              Refresh
            </button>
          </div>
        </div>

        <form onSubmit={applySearch} className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-12">
          <div className="lg:col-span-5">
            <label htmlFor="risk-search" className="mb-1 block text-xs text-slate-400">Search assessments</label>
            <div className="flex gap-2">
              <input
                id="risk-search"
                aria-label="Search risk assessments"
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
                placeholder="Search actor or indicator label..."
                className="w-full rounded-lg border border-slate-700/70 bg-navy-900/70 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-cyan-400/60 focus:outline-none"
              />
              <button type="submit" className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/70 px-3 py-2 text-xs text-slate-200 hover:bg-navy-700">
                <Search size={14} />
                Search
              </button>
            </div>
          </div>
          <div className="lg:col-span-3">
            <label htmlFor="risk-category-filter" className="mb-1 block text-xs text-slate-400">Risk category</label>
            <select
              id="risk-category-filter"
              aria-label="Filter by risk category"
              value={categoryFilter}
              onChange={(event) => { setPage(1); setCategoryFilter(event.target.value); }}
              className="w-full rounded-lg border border-slate-700/70 bg-navy-900/70 px-3 py-2 text-sm text-slate-100 focus:border-cyan-400/60 focus:outline-none"
            >
              <option value="">All categories</option>
              {Object.entries(RISK_CATEGORY_LABELS).map(([key, label]) => (
                <option key={key} value={key}>{label}</option>
              ))}
            </select>
          </div>
          <div className="lg:col-span-2">
            <label htmlFor="risk-entity-filter" className="mb-1 block text-xs text-slate-400">Record type</label>
            <select
              id="risk-entity-filter"
              aria-label="Filter by record type"
              value={entityFilter}
              onChange={(event) => { setPage(1); setEntityFilter(event.target.value); }}
              className="w-full rounded-lg border border-slate-700/70 bg-navy-900/70 px-3 py-2 text-sm text-slate-100 focus:border-cyan-400/60 focus:outline-none"
            >
              <option value="">All types</option>
              <option value="actor">Threat Actor</option>
              <option value="indicator">Indicator</option>
            </select>
          </div>
        </form>

        {loading ? (
          <p className="mt-6 flex items-center gap-2 text-sm text-slate-400">
            <Loader2 size={16} className="animate-spin text-cyan-300" />
            Loading risk assessments...
          </p>
        ) : error ? (
          <div className="mt-6 rounded-lg border border-rose-400/25 bg-rose-400/5 p-4 text-sm text-rose-200">
            <p className="flex items-center gap-2"><AlertTriangle size={16} /> {error}</p>
            <button type="button" onClick={() => setRefreshKey((value) => value + 1)} className="mt-3 rounded-lg border border-rose-400/30 px-3 py-1.5 text-xs hover:bg-rose-400/10">
              Retry
            </button>
          </div>
        ) : items.length === 0 ? (
          <div className="mt-6 rounded-lg border border-slate-700/50 bg-navy-900/40 p-6 text-center">
            <ShieldAlert size={28} className="mx-auto text-slate-500" />
            <p className="mt-3 text-sm text-slate-300">No risk assessments found</p>
            <p className="mt-1 text-xs text-slate-400">
              Click Calculate Risk to generate an explainable analytical estimate from existing records.
            </p>
          </div>
        ) : (
          <>
            <div className="mt-5 overflow-x-auto">
              <table className="min-w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-slate-700/60 text-slate-400">
                    <th className="px-3 py-3 font-medium">Record</th>
                    <th className="px-3 py-3 font-medium">Type</th>
                    <th className="px-3 py-3 font-medium">Score</th>
                    <th className="px-3 py-3 font-medium">Category</th>
                    <th className="px-3 py-3 font-medium">Calculated</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((item) => (
                    <tr
                      key={item.id}
                      onClick={() => setSelected(item)}
                      className={`cursor-pointer border-b border-slate-800/80 transition-colors hover:bg-navy-700/40 ${
                        selected?.id === item.id ? 'bg-cyan-400/5' : ''
                      }`}
                    >
                      <td className="px-3 py-3 font-medium text-slate-100">{item.entity_label}</td>
                      <td className="px-3 py-3 text-slate-400">{RISK_ENTITY_LABELS[item.entity_type] || item.entity_type}</td>
                      <td className="px-3 py-3 font-mono text-cyan-300">{item.overall_score}/100</td>
                      <td className="px-3 py-3">
                        <span className={`inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-medium ring-1 ${riskCategoryStyle(item.risk_category)}`}>
                          {riskCategoryLabel(item.risk_category)}
                        </span>
                      </td>
                      <td className="px-3 py-3 text-xs text-slate-400">{formatRiskTimestamp(item.calculated_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-4 flex items-center justify-between text-xs text-slate-400">
              <span>{count} latest assessment{count === 1 ? '' : 's'}</span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={!previous}
                  onClick={() => setPage((value) => Math.max(1, value - 1))}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-700/70 px-2.5 py-1.5 disabled:opacity-40"
                >
                  <ChevronLeft size={14} /> Previous
                </button>
                <span>Page {page}</span>
                <button
                  type="button"
                  disabled={!next}
                  onClick={() => setPage((value) => value + 1)}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-700/70 px-2.5 py-1.5 disabled:opacity-40"
                >
                  Next <ChevronRight size={14} />
                </button>
              </div>
            </div>
          </>
        )}
      </div>

      {selected && (
        <div className="space-y-6">
          <RiskScoreCard assessment={selected} />
          <RiskBreakdown assessment={selected} />
          <RiskHistory
            entityType={selected.entity_type}
            entityId={selected.entity_id}
            refreshKey={refreshKey}
          />
        </div>
      )}

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 px-4">
          <div className="glass-card w-full max-w-lg p-6" role="dialog" aria-modal="true" aria-labelledby="risk-calc-title">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h3 id="risk-calc-title" className="section-title">Calculate Risk Score</h3>
                <p className="mt-1 text-xs text-slate-400">
                  Produces an explainable analytical estimate from existing public/simulated records without modifying them.
                </p>
              </div>
              <button type="button" onClick={() => setShowModal(false)} aria-label="Close dialog" className="text-slate-400 hover:text-slate-100">
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleCalculate} className="mt-5 space-y-4">
              <div>
                <label htmlFor="risk-entity-type" className="mb-1 block text-xs text-slate-400">Record type</label>
                <select
                  id="risk-entity-type"
                  value={formType}
                  onChange={(event) => setFormType(event.target.value)}
                  className="w-full rounded-lg border border-slate-700/70 bg-navy-900/70 px-3 py-2 text-sm text-slate-100"
                >
                  <option value="actor">Threat Actor</option>
                  <option value="indicator">Indicator</option>
                </select>
              </div>
              <div>
                <label htmlFor="risk-entity-id" className="mb-1 block text-xs text-slate-400">Existing record</label>
                <select
                  id="risk-entity-id"
                  value={formEntityId}
                  onChange={(event) => setFormEntityId(event.target.value)}
                  disabled={optionsLoading}
                  className="w-full rounded-lg border border-slate-700/70 bg-navy-900/70 px-3 py-2 text-sm text-slate-100"
                >
                  <option value="">
                    {optionsLoading ? 'Loading records...' : 'Select a record...'}
                  </option>
                  {options.map((option) => (
                    <option key={option.id} value={option.id}>
                      {formType === 'actor'
                        ? option.name
                        : `${option.indicator_type}: ${option.value}`}
                    </option>
                  ))}
                </select>
                {options.length === 0 && !optionsLoading && (
                  <p className="mt-1 text-xs text-slate-500">No {formType} records available.</p>
                )}
              </div>

              {formError && (
                <p className="rounded-lg border border-rose-400/25 bg-rose-400/5 p-3 text-xs text-rose-200">{formError}</p>
              )}

              <div className="flex justify-end gap-2 pt-2">
                <button type="button" onClick={() => setShowModal(false)} className="rounded-lg border border-slate-700/70 px-4 py-2 text-sm text-slate-300 hover:bg-navy-700">
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving || optionsLoading}
                  className="inline-flex items-center gap-2 rounded-lg bg-cyan-500 px-4 py-2 text-sm font-medium text-navy-950 hover:bg-cyan-400 disabled:opacity-50"
                >
                  {saving && <Loader2 size={15} className="animate-spin" />}
                  Calculate Risk Score
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
