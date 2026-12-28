import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CheckCheck, Filter, Loader2, RefreshCw } from 'lucide-react';
import {
  deleteNotification,
  listNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from '../../services/api';
import NotificationItem from './NotificationItem';

const SEVERITIES = ['', 'critical', 'high', 'medium', 'low', 'info'];
const TYPES = ['', 'indicator', 'evidence', 'risk', 'investigation', 'system'];

export default function NotificationCenter({ pageSize = 10, title = 'Notification Center' }) {
  const navigate = useNavigate();
  const [items, setItems] = useState([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [filters, setFilters] = useState({ severity: '', alert_type: '', is_read: '' });
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    let mounted = true;
    setLoading(true);
    setError(null);
    const params = { page, page_size: pageSize };
    if (filters.severity) params.severity = filters.severity;
    if (filters.alert_type) params.alert_type = filters.alert_type;
    if (filters.is_read !== '') params.is_read = filters.is_read;
    listNotifications(params)
      .then((res) => {
        if (!mounted) return;
        const data = res.data;
        setItems(Array.isArray(data?.results) ? data.results : Array.isArray(data) ? data : []);
        setCount(data?.count ?? (Array.isArray(data) ? data.length : 0));
      })
      .catch((err) => {
        if (!mounted) return;
        setError(err?.response?.data?.detail || 'Failed to load notifications.');
      })
      .finally(() => mounted && setLoading(false));
    return () => {
      mounted = false;
    };
  }, [page, pageSize, filters, refreshKey]);

  const totalPages = Math.max(1, Math.ceil(count / pageSize));

  const updateFilter = (key, value) => {
    setPage(1);
    setFilters((f) => ({ ...f, [key]: value }));
  };

  const handleRead = async (n) => {
    try {
      const res = await markNotificationRead(n.id);
      setItems((prev) => prev.map((x) => (x.id === n.id ? res.data : x)));
    } catch {
      /* keep UI stable */
    }
  };

  const handleDelete = async (n) => {
    try {
      await deleteNotification(n.id);
      setItems((prev) => prev.filter((x) => x.id !== n.id));
      setCount((c) => Math.max(0, c - 1));
    } catch {
      /* keep UI stable */
    }
  };

  const handleReadAll = async () => {
    try {
      await markAllNotificationsRead();
      setItems((prev) => prev.map((x) => ({ ...x, is_read: true })));
    } catch {
      /* keep UI stable */
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h2 className="text-lg font-semibold text-slate-100">{title}</h2>
          <p className="text-sm text-slate-400">Review alerts generated from real investigation and risk events.</p>
        </div>
        <div className="flex items-center gap-2">
          <button type="button" onClick={() => setRefreshKey((k) => k + 1)} className="btn-secondary inline-flex items-center gap-2 text-xs">
            <RefreshCw size={14} /> Refresh
          </button>
          <button type="button" onClick={handleReadAll} className="btn-secondary inline-flex items-center gap-2 text-xs">
            <CheckCheck size={14} /> Mark all read
          </button>
        </div>
      </div>

      <div className="glass-card flex flex-wrap items-center gap-3 p-4">
        <div className="inline-flex items-center gap-2 text-sm text-slate-300"><Filter size={15} className="text-cyan-300" /> Filters</div>
        <label className="text-xs text-slate-400">
          Severity
          <select value={filters.severity} onChange={(e) => updateFilter('severity', e.target.value)} className="ml-2 rounded-md border border-slate-700 bg-navy-900 px-2 py-1.5 text-sm text-slate-200">
            {SEVERITIES.map((s) => <option key={s || 'all'} value={s}>{s || 'All severities'}</option>)}
          </select>
        </label>
        <label className="text-xs text-slate-400">
          Type
          <select value={filters.alert_type} onChange={(e) => updateFilter('alert_type', e.target.value)} className="ml-2 rounded-md border border-slate-700 bg-navy-900 px-2 py-1.5 text-sm text-slate-200">
            {TYPES.map((t) => <option key={t || 'all'} value={t}>{t || 'All types'}</option>)}
          </select>
        </label>
        <label className="text-xs text-slate-400">
          Status
          <select value={filters.is_read} onChange={(e) => updateFilter('is_read', e.target.value)} className="ml-2 rounded-md border border-slate-700 bg-navy-900 px-2 py-1.5 text-sm text-slate-200">
            <option value="">All</option>
            <option value="false">Unread</option>
            <option value="true">Read</option>
          </select>
        </label>
      </div>

      {loading && (
        <div className="glass-card flex items-center gap-2 p-6 text-slate-400">
          <Loader2 size={18} className="animate-spin text-cyan-300" /> Loading notifications...
        </div>
      )}
      {!loading && error && <div className="glass-card p-6 text-sm text-rose-300">{error}</div>}
      {!loading && !error && items.length === 0 && (
        <div className="glass-card p-8 text-center text-sm text-slate-500">No notifications match the current filters.</div>
      )}
      {!loading && !error && items.length > 0 && (
        <div className="space-y-3">
          {items.map((n) => (
            <NotificationItem
              key={n.id}
              notification={n}
              onRead={handleRead}
              onDelete={handleDelete}
              onNavigate={(link) => navigate(link)}
            />
          ))}
        </div>
      )}

      <div className="flex items-center justify-between text-sm text-slate-400">
        <span>{count} total</span>
        <div className="flex items-center gap-2">
          <button type="button" disabled={page <= 1} onClick={() => setPage((p) => p - 1)} className="btn-secondary px-3 py-1.5 text-xs disabled:opacity-40">Prev</button>
          <span>Page {page} / {totalPages}</span>
          <button type="button" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)} className="btn-secondary px-3 py-1.5 text-xs disabled:opacity-40">Next</button>
        </div>
      </div>
    </div>
  );
}
