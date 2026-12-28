import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  CalendarClock,
  Crosshair,
  Loader2,
  Pencil,
  RefreshCw,
  ShieldAlert,
  Trash2,
  UserCheck,
  Users,
} from 'lucide-react';
import CaseActivity from '../components/cases/CaseActivity';
import CaseEvidence from '../components/cases/CaseEvidence';
import CaseForm from '../components/cases/CaseForm';
import CaseNotes from '../components/cases/CaseNotes';
import { useAuth } from '../context/AuthContext';
import { deleteCase, getCase, updateCase } from '../services/api';
import {
  CASE_PRIORITY_LABELS,
  CASE_PRIORITY_STYLES,
  CASE_STATUS_LABELS,
  CASE_STATUS_STYLES,
  errorMessage,
  formatCaseDate,
  formatCaseDateOnly,
} from '../utils/cases';

export default function CaseDetails() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user, isStaff } = useAuth();

  const [caseData, setCaseData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [showEdit, setShowEdit] = useState(false);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState(null);
  const [actionError, setActionError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [updatingField, setUpdatingField] = useState(null);

  const loadCase = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await getCase(id);
      setCaseData(response.data);
    } catch (err) {
      setError(errorMessage(err, 'Unable to load this investigation case.'));
      setCaseData(null);
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadCase();
  }, [loadCase, refreshKey]);

  const refreshAll = () => setRefreshKey((value) => value + 1);

  const canEdit = Boolean(
    caseData && (isStaff || caseData.created_by === user?.id || caseData.assigned_to === user?.id)
  );
  const canDelete = Boolean(caseData && (isStaff || caseData.created_by === user?.id));

  const handleUpdate = async (payload, label) => {
    setUpdatingField(label);
    setActionError(null);
    try {
      await updateCase(id, payload);
      setCaseData((prev) => (prev ? { ...prev, ...payload } : prev));
      setNotice('Case updated.');
      refreshAll();
    } catch (err) {
      setActionError(errorMessage(err, 'Unable to update case.'));
    } finally {
      setUpdatingField(null);
    }
  };

  const handleSaveForm = async (payload) => {
    setSaving(true);
    setFormError(null);
    try {
      await updateCase(id, payload);
      setShowEdit(false);
      setNotice('Case details saved.');
      refreshAll();
    } catch (err) {
      setFormError(errorMessage(err, 'Unable to save case changes.'));
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!window.confirm(`Delete case ${caseData.case_id} ("${caseData.title}")? This cannot be undone.`)) {
      return;
    }
    setDeleting(true);
    setActionError(null);
    try {
      await deleteCase(id);
      navigate('/cases', { replace: true });
    } catch (err) {
      setActionError(errorMessage(err, 'Unable to delete case.'));
    } finally {
      setDeleting(false);
    }
  };

  if (loading) {
    return (
      <div className="glass-card flex flex-col items-center justify-center gap-2 py-16 text-slate-400">
        <Loader2 size={24} className="animate-spin text-cyan-300" />
        <span className="text-sm">Loading investigation case...</span>
      </div>
    );
  }

  if (error || !caseData) {
    return (
      <div className="glass-card flex flex-col items-center justify-center gap-3 py-16 text-center">
        <AlertTriangle size={26} className="text-rose-400" />
        <div>
          <p className="text-sm font-medium text-rose-300">Unable to open case</p>
          <p className="mt-1 text-xs text-slate-400">{error || 'Case not found.'}</p>
        </div>
        <div className="flex items-center gap-2">
          <Link
            to="/cases"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-1.5 text-xs text-slate-300 hover:border-cyan-400/40"
          >
            <ArrowLeft size={13} /> Back to Cases
          </Link>
          <button
            type="button"
            onClick={refreshAll}
            className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-400/30 bg-cyan-500/10 px-3 py-1.5 text-xs text-cyan-200 hover:bg-cyan-500/20"
          >
            <RefreshCw size={13} /> Retry
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          to="/cases"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-cyan-300 hover:text-cyan-200"
        >
          <ArrowLeft size={14} /> Back to Investigations
        </Link>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={refreshAll}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 text-xs text-slate-300 hover:border-cyan-400/40 hover:text-cyan-300"
          >
            <RefreshCw size={14} /> Refresh
          </button>
          {canEdit && (
            <button
              type="button"
              onClick={() => {
                setShowEdit((open) => !open);
                setFormError(null);
              }}
              className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-400/30 bg-cyan-500/10 px-3 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/20"
            >
              <Pencil size={14} /> Edit Case
            </button>
          )}
          {canDelete && (
            <button
              type="button"
              onClick={handleDelete}
              disabled={deleting}
              className="inline-flex items-center gap-1.5 rounded-lg border border-rose-400/30 bg-rose-500/10 px-3 py-2 text-xs font-semibold text-rose-200 hover:bg-rose-500/20 disabled:opacity-50"
            >
              {deleting ? <Loader2 size={14} className="animate-spin" /> : <Trash2 size={14} />}
              Delete
            </button>
          )}
        </div>
      </div>

      {notice && (
        <div className="flex items-center justify-between gap-3 rounded-lg border border-cyan-400/30 bg-cyan-500/10 px-4 py-2.5 text-sm text-cyan-200">
          <span>{notice}</span>
          <button type="button" onClick={() => setNotice(null)} className="text-xs hover:text-cyan-100">
            Dismiss
          </button>
        </div>
      )}
      {actionError && (
        <div className="flex items-start gap-2 rounded-lg border border-rose-400/30 bg-rose-500/10 px-4 py-2.5 text-sm text-rose-200">
          <AlertTriangle size={16} className="mt-0.5 shrink-0" />
          <span>{actionError}</span>
        </div>
      )}

      {showEdit && canEdit && (
        <CaseForm
          initial={caseData}
          isStaff={isStaff}
          currentUser={user}
          submitting={saving}
          error={formError}
          onSubmit={handleSaveForm}
          onCancel={() => {
            setShowEdit(false);
            setFormError(null);
          }}
        />
      )}

      <section className="glass-card p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="font-mono text-xs text-cyan-300">{caseData.case_id}</p>
            <h2 className="mt-1 text-xl font-semibold text-slate-100">{caseData.title}</h2>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`inline-flex items-center rounded-full px-2.5 py-1 text-xs font-medium ring-1 ${
                CASE_STATUS_STYLES[caseData.status] || CASE_STATUS_STYLES.open
              }`}
            >
              {CASE_STATUS_LABELS[caseData.status] || caseData.status}
            </span>
            <span
              className={`inline-flex items-center rounded-full px-2.5 py-1 text-xs font-medium ring-1 ${
                CASE_PRIORITY_STYLES[caseData.priority] || CASE_PRIORITY_STYLES.medium
              }`}
            >
              {CASE_PRIORITY_LABELS[caseData.priority] || caseData.priority}
            </span>
          </div>
        </div>

        {caseData.description && (
          <p className="mt-4 whitespace-pre-wrap text-sm text-slate-300">{caseData.description}</p>
        )}

        <div className="mt-5 grid gap-4 border-t border-slate-700/50 pt-4 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <p className="flex items-center gap-1.5 text-[11px] uppercase tracking-wide text-slate-500">
              <UserCheck size={12} /> Assigned analyst
            </p>
            <p className="mt-1 text-sm text-slate-200">
              {caseData.assigned_to_username || 'Unassigned'}
            </p>
          </div>
          <div>
            <p className="text-[11px] uppercase tracking-wide text-slate-500">Created by</p>
            <p className="mt-1 text-sm text-slate-200">
              {caseData.created_by_username || 'Unknown'}
            </p>
          </div>
          <div>
            <p className="flex items-center gap-1.5 text-[11px] uppercase tracking-wide text-slate-500">
              <CalendarClock size={12} /> Due / Updated
            </p>
            <p className="mt-1 text-sm text-slate-200">
              {formatCaseDateOnly(caseData.due_date)} <span className="text-slate-500">/</span>{' '}
              <span className="font-mono text-xs text-slate-400">{formatCaseDate(caseData.updated_at)}</span>
            </p>
          </div>
          <div>
            <p className="text-[11px] uppercase tracking-wide text-slate-500">Linked records</p>
            <p className="mt-1 text-xs text-slate-300">
              {caseData.evidence_count ?? 0} evidence • {caseData.note_count ?? 0} notes •{' '}
              {caseData.activity_count ?? 0} events
            </p>
          </div>
        </div>

        {canEdit && (
          <div className="mt-5 flex flex-wrap items-center gap-3 border-t border-slate-700/50 pt-4">
            <label className="flex items-center gap-2 text-xs text-slate-400">
              Quick status
              <select
                aria-label="Quick status update"
                value={caseData.status}
                disabled={updatingField !== null}
                onChange={(e) => handleUpdate({ status: e.target.value }, 'status')}
                className="rounded-lg border border-slate-700/70 bg-navy-900/80 px-2.5 py-1.5 text-xs text-slate-100 outline-none focus:border-cyan-400/60 disabled:opacity-50"
              >
                {Object.entries(CASE_STATUS_LABELS).map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </label>
            <label className="flex items-center gap-2 text-xs text-slate-400">
              Quick priority
              <select
                aria-label="Quick priority update"
                value={caseData.priority}
                disabled={updatingField !== null}
                onChange={(e) => handleUpdate({ priority: e.target.value }, 'priority')}
                className="rounded-lg border border-slate-700/70 bg-navy-900/80 px-2.5 py-1.5 text-xs text-slate-100 outline-none focus:border-cyan-400/60 disabled:opacity-50"
              >
                {Object.entries(CASE_PRIORITY_LABELS).map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>
            </label>
            {updatingField && (
              <span className="inline-flex items-center gap-1 text-xs text-cyan-300">
                <Loader2 size={12} className="animate-spin" /> Saving...
              </span>
            )}
          </div>
        )}
      </section>

      <section className="grid gap-6 lg:grid-cols-2">
        <div className="glass-card p-5">
          <div className="flex items-center gap-2">
            <Users size={18} className="text-cyan-300" />
            <h3 className="section-title">Linked Threat Actors</h3>
            <span className="rounded-full bg-cyan-400/10 px-2 py-0.5 font-mono text-xs text-cyan-200">
              {caseData.linked_actors?.length || 0}
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Derived from linked evidence via existing relationships and activities (no duplication).
          </p>
          {!caseData.linked_actors?.length ? (
            <p className="py-4 text-xs text-slate-500">No threat actors linked yet.</p>
          ) : (
            <ul className="mt-3 space-y-2">
              {caseData.linked_actors.map((actor) => (
                <li
                  key={actor.id}
                  className="flex items-center justify-between gap-2 rounded-lg border border-slate-700/50 bg-navy-900/50 px-3 py-2 text-xs"
                >
                  <span className="font-medium text-slate-200">{actor.name}</span>
                  <span className="text-[11px] text-slate-500">{actor.confidence_level}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="glass-card p-5">
          <div className="flex items-center gap-2">
            <Crosshair size={18} className="text-cyan-300" />
            <h3 className="section-title">Linked Indicators</h3>
            <span className="rounded-full bg-cyan-400/10 px-2 py-0.5 font-mono text-xs text-cyan-200">
              {caseData.linked_indicators?.length || 0}
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Reused from existing indicator records associated with linked evidence.
          </p>
          {!caseData.linked_indicators?.length ? (
            <p className="py-4 text-xs text-slate-500">No indicators linked yet.</p>
          ) : (
            <ul className="mt-3 space-y-2">
              {caseData.linked_indicators.map((indicator) => (
                <li
                  key={indicator.id}
                  className="flex items-center justify-between gap-2 rounded-lg border border-slate-700/50 bg-navy-900/50 px-3 py-2 text-xs"
                >
                  <span className="truncate font-mono text-cyan-200" title={indicator.value}>
                    {indicator.value}
                  </span>
                  <span className="shrink-0 text-[11px] text-slate-500">
                    {indicator.indicator_type}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>

      <div className="grid gap-6 xl:grid-cols-2">
        <CaseEvidence
          key={`evidence-${refreshKey}`}
          caseId={id}
          canLink={canEdit}
          canUnlink={canDelete}
          onChanged={refreshAll}
        />
        <CaseNotes
          key={`notes-${refreshKey}`}
          caseId={id}
          canWrite={canEdit}
          onChanged={refreshAll}
        />
      </div>

      <CaseActivity key={`activity-${refreshKey}`} caseId={id} />

      <div className="flex items-center gap-2 rounded-lg border border-cyan-400/20 bg-cyan-400/5 px-4 py-3 text-xs text-slate-400">
        <ShieldAlert size={15} className="shrink-0 text-cyan-300" />
        <span>
          Simulation notice: investigations use fictional/simulated public-style records only.
          Associations are not proof of identity or real-world attribution.
        </span>
      </div>
    </div>
  );
}
