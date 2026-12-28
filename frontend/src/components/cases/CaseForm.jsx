import { useEffect, useState } from 'react';
import { AlertTriangle, Loader2, Save, X } from 'lucide-react';
import { listCaseAssignees } from '../../services/api';
import { CASE_PRIORITY_LABELS, CASE_STATUS_LABELS, errorMessage } from '../../utils/cases';

export default function CaseForm({
  initial = null,
  isStaff = false,
  currentUser = null,
  submitting = false,
  error = null,
  onSubmit,
  onCancel,
}) {
  const editing = Boolean(initial);
  const [form, setForm] = useState({
    case_id: initial?.case_id || '',
    title: initial?.title || '',
    description: initial?.description || '',
    priority: initial?.priority || 'medium',
    status: initial?.status || 'open',
    assigned_to: initial?.assigned_to != null ? String(initial.assigned_to) : '',
    due_date: initial?.due_date ? String(initial.due_date).slice(0, 10) : '',
  });
  const [assignees, setAssignees] = useState([]);
  const [assigneesError, setAssigneesError] = useState(null);
  const [localError, setLocalError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    listCaseAssignees()
      .then((response) => {
        if (!cancelled) setAssignees(response.data?.results || []);
      })
      .catch((err) => {
        if (!cancelled) setAssigneesError(errorMessage(err, 'Unable to load analysts.'));
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const update = (key, value) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    setLocalError(null);
  };

  const handleSubmit = (event) => {
    event.preventDefault();
    if (!form.title.trim()) {
      setLocalError('A case title is required.');
      return;
    }
    const payload = {
      title: form.title.trim(),
      description: form.description.trim(),
      priority: form.priority,
      status: form.status,
      assigned_to: form.assigned_to ? Number(form.assigned_to) : null,
      due_date: form.due_date || null,
    };
    if (!editing && form.case_id.trim()) payload.case_id = form.case_id.trim();
    onSubmit(payload);
  };

  const assigneeOptions = isStaff
    ? assignees
    : assignees.length
      ? assignees
      : currentUser
        ? [{ id: currentUser.id, username: currentUser.username }]
        : [];

  return (
    <form onSubmit={handleSubmit} className="glass-card space-y-4 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="section-title">{editing ? `Edit ${initial.case_id}` : 'Create Investigation Case'}</h2>
          <p className="mt-1 text-xs text-slate-400">
            Fictional/simulated investigation tracking only. No private data.
          </p>
        </div>
        <button
          type="button"
          onClick={onCancel}
          className="rounded-md p-1.5 text-slate-400 hover:bg-navy-700 hover:text-slate-100"
          aria-label="Close form"
        >
          <X size={16} />
        </button>
      </div>

      {(localError || error) && (
        <div className="flex items-start gap-2 rounded-lg border border-rose-400/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
          <AlertTriangle size={15} className="mt-0.5 shrink-0" />
          <span>{localError || error}</span>
        </div>
      )}
      {assigneesError && !assigneeOptions.length && (
        <p className="text-xs text-amber-300">{assigneesError}</p>
      )}

      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="case-title" className="mb-1.5 block text-xs font-medium text-slate-300">
            Title <span className="text-rose-400">*</span>
          </label>
          <input
            id="case-title"
            type="text"
            maxLength={200}
            value={form.title}
            onChange={(e) => update('title', e.target.value)}
            placeholder="Fictional investigation title"
            className="w-full rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 text-sm text-slate-100 outline-none placeholder:text-slate-500 focus:border-cyan-400/60"
          />
        </div>
        <div>
          <label htmlFor="case-id" className="mb-1.5 block text-xs font-medium text-slate-300">
            Case ID {!editing && <span className="text-slate-500">(optional — auto-generated)</span>}
          </label>
          <input
            id="case-id"
            type="text"
            maxLength={40}
            value={form.case_id}
            onChange={(e) => update('case_id', e.target.value)}
            disabled={editing}
            placeholder="Auto-generated"
            className="w-full rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 font-mono text-sm text-cyan-200 outline-none placeholder:text-slate-500 focus:border-cyan-400/60 disabled:opacity-60"
          />
        </div>
      </div>

      <div>
        <label htmlFor="case-description" className="mb-1.5 block text-xs font-medium text-slate-300">
          Description
        </label>
        <textarea
          id="case-description"
          rows={3}
          value={form.description}
          onChange={(e) => update('description', e.target.value)}
          placeholder="Scope, fictional/simulated context, and analyst objectives"
          className="w-full rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 text-sm text-slate-100 outline-none placeholder:text-slate-500 focus:border-cyan-400/60"
        />
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <label htmlFor="case-priority" className="mb-1.5 block text-xs font-medium text-slate-300">
            Priority
          </label>
          <select
            id="case-priority"
            value={form.priority}
            onChange={(e) => update('priority', e.target.value)}
            className="w-full rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-400/60"
          >
            {Object.entries(CASE_PRIORITY_LABELS).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="case-status" className="mb-1.5 block text-xs font-medium text-slate-300">
            Status
          </label>
          <select
            id="case-status"
            value={form.status}
            onChange={(e) => update('status', e.target.value)}
            className="w-full rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-400/60"
          >
            {Object.entries(CASE_STATUS_LABELS).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="case-assignee" className="mb-1.5 block text-xs font-medium text-slate-300">
            Assigned analyst
          </label>
          <select
            id="case-assignee"
            value={form.assigned_to}
            onChange={(e) => update('assigned_to', e.target.value)}
            className="w-full rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-400/60"
          >
            <option value="">Unassigned</option>
            {assigneeOptions.map((user) => (
              <option key={user.id} value={String(user.id)}>
                {user.username}{user.is_staff ? ' (Staff)' : ''}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="case-due-date" className="mb-1.5 block text-xs font-medium text-slate-300">
            Due date (optional)
          </label>
          <input
            id="case-due-date"
            type="date"
            value={form.due_date}
            onChange={(e) => update('due_date', e.target.value)}
            className="w-full rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 text-sm text-slate-100 outline-none focus:border-cyan-400/60"
          />
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-end gap-2 border-t border-slate-700/50 pt-4">
        <button
          type="button"
          onClick={onCancel}
          className="rounded-lg border border-slate-700/70 bg-navy-900/80 px-4 py-2 text-xs font-medium text-slate-300 hover:border-cyan-400/40"
        >
          Cancel
        </button>
        <button
          type="submit"
          disabled={submitting}
          className="inline-flex items-center gap-2 rounded-lg bg-cyan-500/20 px-4 py-2 text-sm font-semibold text-cyan-200 ring-1 ring-cyan-400/40 transition-colors hover:bg-cyan-500/30 disabled:opacity-50"
        >
          {submitting ? <Loader2 size={15} className="animate-spin" /> : <Save size={15} />}
          {submitting ? 'Saving...' : editing ? 'Save Changes' : 'Create Case'}
        </button>
      </div>
    </form>
  );
}
