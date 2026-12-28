import { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  Loader2,
  MessageSquarePlus,
  RefreshCw,
  StickyNote,
} from 'lucide-react';
import { addCaseNote, getCaseNotes } from '../../services/api';
import { errorMessage, extractResults, formatCaseDate } from '../../utils/cases';

export default function CaseNotes({ caseId, canWrite = false, onChanged }) {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [draft, setDraft] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [actionError, setActionError] = useState(null);

  const loadNotes = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await getCaseNotes(caseId, { page_size: 50 });
      setItems(extractResults(response.data));
    } catch (err) {
      setError(errorMessage(err, 'Unable to load analyst notes.'));
      setItems([]);
    } finally {
      setLoading(false);
    }
  }, [caseId]);

  useEffect(() => {
    loadNotes();
  }, [loadNotes]);

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (!draft.trim()) {
      setActionError('Enter note text before saving.');
      return;
    }
    setSubmitting(true);
    setActionError(null);
    try {
      await addCaseNote(caseId, { note: draft.trim() });
      setDraft('');
      await loadNotes();
      if (onChanged) onChanged();
    } catch (err) {
      setActionError(errorMessage(err, 'Unable to add note.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <section className="glass-card overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-700/50 px-5 py-4">
        <div className="flex items-center gap-2">
          <StickyNote size={18} className="text-cyan-300" />
          <h3 className="section-title">Analyst Notes</h3>
          <span className="rounded-full bg-cyan-400/10 px-2 py-0.5 font-mono text-xs text-cyan-200">
            {loading ? '—' : items.length}
          </span>
        </div>
        <button
          type="button"
          onClick={loadNotes}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/70 bg-navy-900/80 px-2.5 py-1.5 text-xs text-slate-300 hover:border-cyan-400/40 hover:text-cyan-300 disabled:opacity-50"
        >
          <RefreshCw size={13} className={loading ? 'animate-spin' : ''} /> Refresh
        </button>
      </div>

      <div className="space-y-4 p-5">
        {canWrite && (
          <form onSubmit={handleSubmit} className="space-y-2">
            <label htmlFor="case-note-input" className="block text-xs font-medium text-slate-300">
              Add a note
            </label>
            <textarea
              id="case-note-input"
              rows={3}
              value={draft}
              onChange={(e) => {
                setDraft(e.target.value);
                setActionError(null);
              }}
              placeholder="Record a fictional/simulated triage observation or next step..."
              className="w-full rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 text-sm text-slate-100 outline-none placeholder:text-slate-500 focus:border-cyan-400/60"
            />
            {actionError && (
              <p className="flex items-center gap-1.5 text-xs text-rose-300">
                <AlertTriangle size={13} /> {actionError}
              </p>
            )}
            <div className="flex justify-end">
              <button
                type="submit"
                disabled={submitting}
                className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-500/20 px-3 py-1.5 text-xs font-semibold text-cyan-200 ring-1 ring-cyan-400/40 hover:bg-cyan-500/30 disabled:opacity-50"
              >
                {submitting ? <Loader2 size={13} className="animate-spin" /> : <MessageSquarePlus size={13} />}
                {submitting ? 'Saving...' : 'Add Note'}
              </button>
            </div>
          </form>
        )}

        {loading ? (
          <div className="flex items-center gap-2 py-6 text-xs text-slate-400">
            <Loader2 size={15} className="animate-spin text-cyan-300" /> Loading notes...
          </div>
        ) : error ? (
          <div className="flex flex-col items-start gap-2 rounded-lg border border-rose-400/30 bg-rose-500/10 px-3 py-4 text-xs text-rose-200">
            <span className="flex items-center gap-1.5 font-medium">
              <AlertTriangle size={14} /> Unable to load analyst notes
            </span>
            <span>{error}</span>
            <button
              type="button"
              onClick={loadNotes}
              className="rounded border border-rose-400/30 px-2 py-1 hover:bg-rose-500/15"
            >
              Retry
            </button>
          </div>
        ) : !items.length ? (
          <p className="py-4 text-center text-xs text-slate-500">
            No notes yet. {canWrite ? 'Add the first analyst note above.' : 'Notes added by the case team will appear here.'}
          </p>
        ) : (
          <ul className="space-y-3">
            {items.map((item) => (
              <li
                key={item.id}
                className="rounded-lg border border-slate-700/50 bg-navy-900/50 p-3"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
                  <span className="font-medium text-cyan-300">
                    {item.author_username || 'Unknown analyst'}
                  </span>
                  <span className="font-mono">{formatCaseDate(item.created_at)}</span>
                </div>
                <p className="mt-2 whitespace-pre-wrap text-sm text-slate-200">{item.note}</p>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
