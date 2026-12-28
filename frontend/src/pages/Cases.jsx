import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  BriefcaseBusiness,
  CircleDot,
  Clock,
  FilePlus2,
  FolderKanban,
  Loader2,
  Pencil,
  RefreshCw,
  Search,
  ShieldAlert,
  Trash2,
} from 'lucide-react';
import CaseForm from '../components/cases/CaseForm';
import StatCard from '../components/common/StatCard';
import { useAuth } from '../context/AuthContext';
import { createCase, deleteCase, getCaseSummary, listCases, updateCase } from '../services/api';
import {
  CASE_PRIORITY_LABELS,
  CASE_PRIORITY_STYLES,
  CASE_STATUS_LABELS,
  CASE_STATUS_STYLES,
  errorMessage,
  formatCaseDate,
  formatCaseDateOnly,
} from '../utils/cases';

const PAGE_SIZE = 10;

function StatusBadge({ status }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-medium ring-1 ${
        CASE_STATUS_STYLES[status] || CASE_STATUS_STYLES.open
      }`}
    >
      {CASE_STATUS_LABELS[status] || status}
    </span>
  );
}

function PriorityBadge({ priority }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-medium ring-1 ${
        CASE_PRIORITY_STYLES[priority] || CASE_PRIORITY_STYLES.medium
      }`}
    >
      {CASE_PRIORITY_LABELS[priority] || priority}
    </span>
  );
}

export default function Cases() {
  const { user, isStaff } = useAuth();
  const [summary, setSummary] = useState(null);
  const [items, setItems] = useState([]);
  const [count, setCount] = useState(0);
  const [next, setNext] = useState(null);
  const [previous, setPrevious] = useState(null);
  const [loading, setLoading] = useState(true);
  const [summaryLoading, setSummaryLoading] = useState(true);
  const [error, setError] = useState(null);

  const [searchInput, setSearchInput] = useState('');
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [priorityFilter, setPriorityFilter] = useState('');
  const [page, setPage] = useState(1);
  const [refreshKey, setRefreshKey] = useState(0);

  const [showForm, setShowForm] = useState(false);
  const [editing, setEditing] = useState(null);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [deletingId, setDeletingId] = useState(null);

  const canDelete = (item) => isStaff || item.created_by === user?.id;
  const canEdit = (item) =>
    isStaff || item.created_by === user?.id || item.assigned_to === user?.id;

  const loadSummary = useCallback(async () => {
    setSummaryLoading(true);
    try {
      const response = await getCaseSummary();
      setSummary(response.data);
    } catch (err) {
      setSummary(null);
    } finally {
      setSummaryLoading(false);
    }
  }, []);

  const loadCases = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = { page, page_size: PAGE_SIZE };
      if (search) params.search = search;
      if (statusFilter) params.status = statusFilter;
      if (priorityFilter) params.priority = priorityFilter;
      const response = await listCases(params);
      setItems(response.data?.results || []);
      setCount(response.data?.count ?? 0);
      setNext(response.data?.next || null);
      setPrevious(response.data?.previous || null);
    } catch (err) {
      setError(errorMessage(err, 'Unable to load investigation cases.'));
      setItems([]);
      setCount(0);
      setNext(null);
      setPrevious(null);
    } finally {
      setLoading(false);
    }
  }, [page, search, statusFilter, priorityFilter]);

  useEffect(() => {
    loadCases();
  }, [loadCases, refreshKey]);

  useEffect(() => {
    loadSummary();
  }, [loadSummary, refreshKey]);

  const refreshAll = () => {
    setRefreshKey((value) => value + 1);
  };

  const handleSearch = (event) => {
    event.preventDefault();
    setSearch(searchInput.trim());
    setPage(1);
  };

  const openCreate = () => {
    setEditing(null);
    setFormError(null);
    setNotice(null);
    setShowForm(true);
  };

  const openEdit = (item) => {
    setEditing(item);
    setFormError(null);
    setNotice(null);
    setShowForm(true);
  };

  const handleSave = async (payload) => {
    setSaving(true);
    setFormError(null);
    try {
      if (editing) {
        await updateCase(editing.id, payload);
        setNotice(`Case ${editing.case_id} updated.`);
      } else {
        const response = await createCase(payload);
        setNotice(`Case ${response.data.case_id} created.`);
      }
      setShowForm(false);
      setEditing(null);
      refreshAll();
    } catch (err) {
      setFormError(errorMessage(err, 'Unable to save case.'));
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (item) => {
    if (!window.confirm(`Delete case ${item.case_id} ("${item.title}")? This cannot be undone.`)) {
      return;
    }
    setDeletingId(item.id);
    setNotice(null);
    try {
      await deleteCase(item.id);
      setNotice(`Case ${item.case_id} deleted.`);
      refreshAll();
    } catch (err) {
      setError(errorMessage(err, 'Unable to delete case.'));
    } finally {
      setDeletingId(null);
    }
  };

  const stats = [
    { title: 'Total Cases', value: summaryLoading ? '—' : summary?.total_cases ?? 0, icon: FolderKanban, tone: 'cyan' },
    { title: 'Open Cases', value: summaryLoading ? '—' : summary?.open_cases ?? 0, icon: CircleDot, tone: 'blue' },
    { title: 'In Progress', value: summaryLoading ? '—' : summary?.in_progress_cases ?? 0, icon: Clock, tone: 'amber' },
    { title: 'Critical Priority', value: summaryLoading ? '—' : summary?.critical_cases ?? 0, icon: ShieldAlert, tone: 'rose' },
  ];

  return (
    <div className="space-y-6">
      {notice && (
        <div className="flex items-center justify-between gap-3 rounded-lg border border-cyan-400/30 bg-cyan-500/10 px-4 py-2.5 text-sm text-cyan-200">
          <span>{notice}</span>
          <button
            type="button"
            onClick={() => setNotice(null)}
            className="text-xs text-cyan-300/80 hover:text-cyan-100"
          >
            Dismiss
          </button>
        </div>
      )}
      {error && !(loading && !items.length) && (
        <div className="flex items-start gap-2 rounded-lg border border-rose-400/30 bg-rose-500/10 px-4 py-2.5 text-sm text-rose-200">
          <AlertTriangle size={16} className="mt-0.5 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map((stat) => (
          <StatCard key={stat.title} {...stat} />
        ))}
      </section>

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="section-title">Investigation Cases</h2>
          <p className="mt-1 text-sm text-slate-400">
            Track fictional/simulated investigations, analyst notes, and linked evidence.
          </p>
        </div>
        <button
          type="button"
          onClick={() => (showForm ? setShowForm(false) : openCreate())}
          className="inline-flex items-center gap-2 self-start rounded-lg bg-cyan-500/20 px-4 py-2 text-sm font-semibold text-cyan-200 ring-1 ring-cyan-400/40 transition-colors hover:bg-cyan-500/30"
        >
          <FilePlus2 size={16} /> {showForm ? 'Hide Form' : 'Create Case'}
        </button>
      </div>

      {showForm && (
        <CaseForm
          initial={editing}
          isStaff={isStaff}
          currentUser={user}
          submitting={saving}
          error={formError}
          onSubmit={handleSave}
          onCancel={() => {
            setShowForm(false);
            setEditing(null);
            setFormError(null);
          }}
        />
      )}

      <section className="glass-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <BriefcaseBusiness size={16} className="text-cyan-300" />
            <h3 className="section-title">Recently Updated Cases</h3>
          </div>
          <a
            href="#case-library"
            className="inline-flex items-center gap-1 text-xs text-cyan-300 hover:text-cyan-200"
          >
            All cases below <ArrowRight size={12} />
          </a>
        </div>
        {summaryLoading ? (
          <div className="flex items-center gap-2 py-4 text-xs text-slate-400">
            <Loader2 size={14} className="animate-spin text-cyan-300" /> Loading recent cases...
          </div>
        ) : !summary?.recently_updated?.length ? (
          <p className="py-3 text-xs text-slate-500">No cases yet. Create one to begin tracking.</p>
        ) : (
          <ul className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
            {summary.recently_updated.map((item) => (
              <li key={item.id}>
                <Link
                  to={`/cases/${item.id}`}
                  className="block rounded-lg border border-slate-700/50 bg-navy-900/50 p-3 transition-colors hover:border-cyan-400/40"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono text-[11px] text-cyan-300">{item.case_id}</span>
                    <PriorityBadge priority={item.priority} />
                  </div>
                  <p className="mt-1 truncate text-xs font-medium text-slate-200" title={item.title}>
                    {item.title}
                  </p>
                  <div className="mt-1.5 flex items-center justify-between gap-2 text-[11px] text-slate-500">
                    <span>{CASE_STATUS_LABELS[item.status] || item.status}</span>
                    <span className="font-mono">{String(item.updated_at || '').slice(0, 10)}</span>
                  </div>
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section id="case-library" className="glass-card overflow-hidden">
        <div className="flex flex-col gap-3 border-b border-slate-700/50 px-5 py-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap items-center gap-2">
            <form onSubmit={handleSearch} className="flex items-center gap-2">
              <div className="relative">
                <Search size={14} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
                <input
                  type="search"
                  aria-label="Search cases"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="Search ID or title..."
                  className="w-52 rounded-lg border border-slate-700/70 bg-navy-900/80 py-2 pl-8 pr-3 text-xs text-slate-100 outline-none placeholder:text-slate-500 focus:border-cyan-400/60 sm:w-64"
                />
              </div>
              <button
                type="submit"
                className="rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 text-xs font-medium text-slate-300 hover:border-cyan-400/40 hover:text-cyan-300"
              >
                Search
              </button>
            </form>
            <select
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value);
                setPage(1);
              }}
              className="rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 text-xs text-slate-200 outline-none focus:border-cyan-400/60"
            >
              <option value="">All statuses</option>
              {Object.entries(CASE_STATUS_LABELS).map(([value, label]) => (
                <option key={value} value={value}>{label}</option>
              ))}
            </select>
            <select
              aria-label="Filter by priority"
              value={priorityFilter}
              onChange={(e) => {
                setPriorityFilter(e.target.value);
                setPage(1);
              }}
              className="rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 text-xs text-slate-200 outline-none focus:border-cyan-400/60"
            >
              <option value="">All priorities</option>
              {Object.entries(CASE_PRIORITY_LABELS).map(([value, label]) => (
                <option key={value} value={value}>{label}</option>
              ))}
            </select>
          </div>
          <button
            type="button"
            onClick={refreshAll}
            disabled={loading}
            className="inline-flex items-center gap-1.5 self-start rounded-lg border border-slate-700/70 bg-navy-800/80 px-3 py-2 text-xs font-medium text-slate-300 hover:border-cyan-400/40 hover:text-cyan-300 disabled:opacity-50 lg:self-auto"
          >
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} /> Refresh
          </button>
        </div>

        {loading ? (
          <div className="flex flex-col items-center justify-center gap-2 py-12 text-slate-400">
            <Loader2 size={22} className="animate-spin text-cyan-300" />
            <span className="text-sm">Loading investigation cases...</span>
          </div>
        ) : error && !items.length ? (
          <div className="flex flex-col items-center justify-center gap-3 py-12 text-center">
            <AlertTriangle size={24} className="text-rose-400" />
            <div>
              <p className="text-sm font-medium text-rose-300">Unable to load cases</p>
              <p className="mt-1 text-xs text-slate-400">{error}</p>
            </div>
            <button
              type="button"
              onClick={refreshAll}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-1.5 text-xs font-medium text-slate-300 hover:border-cyan-400/40"
            >
              <RefreshCw size={14} /> Retry
            </button>
          </div>
        ) : !items.length ? (
          <div className="flex flex-col items-center justify-center gap-2 py-12 text-center text-slate-400">
            <FolderKanban size={26} className="text-slate-500" />
            <p className="text-sm font-medium text-slate-300">No cases found</p>
            <p className="max-w-md text-xs text-slate-500">
              {search || statusFilter || priorityFilter
                ? 'Try clearing your search or filters.'
                : 'Create an investigation case to start tracking fictional/simulated activity.'}
            </p>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-700/60 text-slate-400">
                  <th className="px-3 py-3 font-medium">Case ID</th>
                  <th className="px-3 py-3 font-medium">Title</th>
                  <th className="px-3 py-3 font-medium">Priority</th>
                  <th className="px-3 py-3 font-medium">Status</th>
                  <th className="px-3 py-3 font-medium">Assigned</th>
                  <th className="px-3 py-3 font-medium">Due</th>
                  <th className="px-3 py-3 font-medium">Updated</th>
                  <th className="px-3 py-3 font-medium text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {items.map((item) => (
                  <tr key={item.id} className="border-b border-slate-800/80 hover:bg-navy-800/40">
                    <td className="px-3 py-3 font-mono text-xs text-cyan-300">
                      <Link to={`/cases/${item.id}`} className="hover:underline">
                        {item.case_id}
                      </Link>
                    </td>
                    <td className="max-w-xs truncate px-3 py-3 text-slate-100" title={item.title}>
                      <Link to={`/cases/${item.id}`} className="hover:text-cyan-200">
                        {item.title}
                      </Link>
                    </td>
                    <td className="px-3 py-3"><PriorityBadge priority={item.priority} /></td>
                    <td className="px-3 py-3"><StatusBadge status={item.status} /></td>
                    <td className="px-3 py-3 text-xs text-slate-300">
                      {item.assigned_to_username || 'Unassigned'}
                    </td>
                    <td className="px-3 py-3 font-mono text-xs text-slate-400">
                      {formatCaseDateOnly(item.due_date)}
                    </td>
                    <td className="px-3 py-3 font-mono text-xs text-slate-400">
                      {formatCaseDate(item.updated_at)}
                    </td>
                    <td className="px-3 py-3">
                      <div className="flex items-center justify-end gap-1.5">
                        <Link
                          to={`/cases/${item.id}`}
                          title="View case"
                          className="rounded-md border border-slate-700/70 bg-navy-900/70 px-2 py-1.5 text-xs text-cyan-300 hover:border-cyan-400/40"
                        >
                          View
                        </Link>
                        {canEdit(item) && (
                          <button
                            type="button"
                            onClick={() => openEdit(item)}
                            title="Edit case"
                            className="rounded-md border border-slate-700/70 bg-navy-900/70 p-1.5 text-slate-300 hover:border-cyan-400/40 hover:text-cyan-300"
                          >
                            <Pencil size={14} />
                          </button>
                        )}
                        {canDelete(item) && (
                          <button
                            type="button"
                            onClick={() => handleDelete(item)}
                            disabled={deletingId === item.id}
                            title="Delete case"
                            className="rounded-md border border-slate-700/70 bg-navy-900/70 p-1.5 text-rose-300 hover:border-rose-400/40 disabled:opacity-50"
                          >
                            {deletingId === item.id ? (
                              <Loader2 size={14} className="animate-spin" />
                            ) : (
                              <Trash2 size={14} />
                            )}
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {(previous || next) && (
          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-700/50 px-5 py-3 text-xs text-slate-400">
            <span>{count} case{count === 1 ? '' : 's'} • Page {page}</span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={!previous || loading}
                onClick={() => setPage((value) => Math.max(1, value - 1))}
                className="rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-1.5 text-slate-300 hover:border-cyan-400/40 disabled:opacity-40"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={!next || loading}
                onClick={() => setPage((value) => value + 1)}
                className="rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-1.5 text-slate-300 hover:border-cyan-400/40 disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
