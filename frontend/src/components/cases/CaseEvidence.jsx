import { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  Link2,
  Loader2,
  Paperclip,
  RefreshCw,
  Trash2,
} from 'lucide-react';
import {
  getCaseEvidence,
  linkCaseEvidence,
  listEvidence,
  unlinkCaseEvidence,
} from '../../services/api';
import { errorMessage, extractResults, formatCaseDate } from '../../utils/cases';

export default function CaseEvidence({
  caseId,
  canLink = false,
  canUnlink = false,
  onChanged,
}) {
  const [links, setLinks] = useState([]);
  const [available, setAvailable] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedEvidence, setSelectedEvidence] = useState('');
  const [notes, setNotes] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [removingId, setRemovingId] = useState(null);
  const [actionError, setActionError] = useState(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [linksResponse, evidenceResponse] = await Promise.all([
        getCaseEvidence(caseId, { page_size: 100 }),
        canLink ? listEvidence({ page_size: 100 }) : Promise.resolve({ data: { results: [] } }),
      ]);
      setLinks(extractResults(linksResponse.data));
      setAvailable(extractResults(evidenceResponse.data));
    } catch (err) {
      setError(errorMessage(err, 'Unable to load case evidence.'));
      setLinks([]);
    } finally {
      setLoading(false);
    }
  }, [caseId, canLink]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const linkedIds = new Set(links.map((item) => item.evidence));
  const choices = available.filter((item) => !linkedIds.has(item.id));

  const handleLink = async (event) => {
    event.preventDefault();
    if (!selectedEvidence) {
      setActionError('Select an existing evidence record to link.');
      return;
    }
    setSubmitting(true);
    setActionError(null);
    try {
      await linkCaseEvidence(caseId, {
        evidence: Number(selectedEvidence),
        notes: notes.trim(),
      });
      setSelectedEvidence('');
      setNotes('');
      await loadAll();
      if (onChanged) onChanged();
    } catch (err) {
      setActionError(errorMessage(err, 'Unable to link evidence.'));
    } finally {
      setSubmitting(false);
    }
  };

  const handleUnlink = async (item) => {
    if (
      !window.confirm(
        `Unlink "${item.evidence_detail?.title || `Evidence #${item.evidence}`}" from this case? The original evidence record will be preserved.`
      )
    ) {
      return;
    }
    setRemovingId(item.evidence);
    setActionError(null);
    try {
      await unlinkCaseEvidence(caseId, item.evidence);
      await loadAll();
      if (onChanged) onChanged();
    } catch (err) {
      setActionError(errorMessage(err, 'Unable to unlink evidence.'));
    } finally {
      setRemovingId(null);
    }
  };

  return (
    <section className="glass-card overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-700/50 px-5 py-4">
        <div className="flex items-center gap-2">
          <Paperclip size={18} className="text-cyan-300" />
          <h3 className="section-title">Linked Evidence</h3>
          <span className="rounded-full bg-cyan-400/10 px-2 py-0.5 font-mono text-xs text-cyan-200">
            {loading ? '—' : links.length}
          </span>
        </div>
        <button
          type="button"
          onClick={loadAll}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/70 bg-navy-900/80 px-2.5 py-1.5 text-xs text-slate-300 hover:border-cyan-400/40 hover:text-cyan-300 disabled:opacity-50"
        >
          <RefreshCw size={13} className={loading ? 'animate-spin' : ''} /> Refresh
        </button>
      </div>

      <div className="space-y-4 p-5">
        {actionError && (
          <div className="flex items-start gap-2 rounded-lg border border-rose-400/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
            <AlertTriangle size={14} className="mt-0.5 shrink-0" />
            <span>{actionError}</span>
          </div>
        )}

        {canLink && (
          <form onSubmit={handleLink} className="space-y-2 rounded-lg border border-slate-700/50 bg-navy-900/50 p-3">
            <label htmlFor="link-existing-evidence" className="block text-xs font-medium text-slate-300">
              Link existing evidence record (reused, never duplicated)
            </label>
            <div className="flex flex-col gap-2 sm:flex-row">
              <select
                id="link-existing-evidence"
                value={selectedEvidence}
                onChange={(e) => {
                  setSelectedEvidence(e.target.value);
                  setActionError(null);
                }}
                className="min-w-0 flex-1 rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 text-xs text-slate-100 outline-none focus:border-cyan-400/60"
              >
                <option value="">Select existing evidence...</option>
                {choices.map((item) => (
                  <option key={item.id} value={String(item.id)}>
                    #{item.id} — {item.title} ({item.source_name})
                  </option>
                ))}
              </select>
              <input
                type="text"
                maxLength={500}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Optional link notes"
                aria-label="Optional link notes"
                className="min-w-0 flex-1 rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 text-xs text-slate-100 outline-none placeholder:text-slate-500 focus:border-cyan-400/60"
              />
              <button
                type="submit"
                disabled={submitting || !choices.length}
                className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-cyan-500/20 px-3 py-2 text-xs font-semibold text-cyan-200 ring-1 ring-cyan-400/40 hover:bg-cyan-500/30 disabled:opacity-50"
              >
                {submitting ? <Loader2 size={13} className="animate-spin" /> : <Link2 size={13} />}
                Link Evidence
              </button>
            </div>
            {!choices.length && !loading && (
              <p className="text-[11px] text-slate-500">
                All available evidence records are already linked to this case.
              </p>
            )}
          </form>
        )}

        {loading ? (
          <div className="flex items-center gap-2 py-5 text-xs text-slate-400">
            <Loader2 size={15} className="animate-spin text-cyan-300" /> Loading evidence links...
          </div>
        ) : error ? (
          <div className="flex flex-col items-start gap-2 rounded-lg border border-rose-400/30 bg-rose-500/10 px-3 py-4 text-xs text-rose-200">
            <span className="flex items-center gap-1.5 font-medium">
              <AlertTriangle size={14} /> Unable to load evidence
            </span>
            <span>{error}</span>
            <button
              type="button"
              onClick={loadAll}
              className="rounded border border-rose-400/30 px-2 py-1 hover:bg-rose-500/15"
            >
              Retry
            </button>
          </div>
        ) : !links.length ? (
          <p className="py-4 text-center text-xs text-slate-500">
            No evidence linked yet. {canLink ? 'Choose an existing record above.' : ''}
          </p>
        ) : (
          <ul className="space-y-2">
            {links.map((item) => (
              <li
                key={item.id}
                className="flex flex-col gap-2 rounded-lg border border-slate-700/50 bg-navy-900/50 p-3 sm:flex-row sm:items-start sm:justify-between"
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-[11px] text-cyan-300">
                      EVD #{item.evidence}
                    </span>
                    <span className="rounded-full bg-violet-500/10 px-2 py-0.5 text-[10px] text-violet-300 ring-1 ring-violet-400/20">
                      {item.evidence_detail?.data_classification || 'simulated'}
                    </span>
                  </div>
                  <p className="mt-1 text-sm font-medium text-slate-100">
                    {item.evidence_detail?.title || `Evidence #${item.evidence}`}
                  </p>
                  <p className="mt-0.5 text-xs text-slate-400">
                    {item.evidence_detail?.source_name || '—'}
                    {' • '}Linked by {item.added_by_username || 'unknown'}
                    {' • '}{formatCaseDate(item.added_at)}
                  </p>
                  {item.notes && <p className="mt-1.5 text-xs text-slate-300">{item.notes}</p>}
                </div>
                {canUnlink && (
                  <button
                    type="button"
                    onClick={() => handleUnlink(item)}
                    disabled={removingId === item.evidence}
                    title="Unlink evidence"
                    className="inline-flex shrink-0 items-center gap-1.5 self-start rounded-md border border-slate-700/70 bg-navy-900/70 px-2.5 py-1.5 text-xs text-rose-300 hover:border-rose-400/40 disabled:opacity-50"
                  >
                    {removingId === item.evidence ? (
                      <Loader2 size={13} className="animate-spin" />
                    ) : (
                      <Trash2 size={13} />
                    )}
                    Unlink
                  </button>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
