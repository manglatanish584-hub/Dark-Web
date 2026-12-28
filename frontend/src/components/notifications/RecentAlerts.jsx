import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AlertTriangle, Bell, Loader2 } from 'lucide-react';
import {
  deleteNotification,
  getUnreadNotificationCount,
  listNotifications,
  markNotificationRead,
} from '../../services/api';
import NotificationItem from './NotificationItem';

const EMPTY_SUMMARY = { unread_count: 0, critical_unread_count: 0, high_unread_count: 0 };

export default function RecentAlerts() {
  const navigate = useNavigate();
  const [items, setItems] = useState([]);
  const [summary, setSummary] = useState(EMPTY_SUMMARY);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    let mounted = true;
    Promise.all([listNotifications({ page_size: 5 }), getUnreadNotificationCount()])
      .then(([listRes, countRes]) => {
        if (!mounted) return;
        const data = listRes.data;
        setItems(Array.isArray(data?.results) ? data.results : Array.isArray(data) ? data : []);
        setSummary(countRes.data || EMPTY_SUMMARY);
      })
      .catch((err) => {
        if (!mounted) return;
        setError(err?.response?.data?.detail || 'Failed to load alerts.');
      })
      .finally(() => mounted && setLoading(false));
    return () => { mounted = false; };
  }, [refreshKey]);

  const handleRead = useCallback(async (n) => {
    if (n.is_read) return;
    try {
      const res = await markNotificationRead(n.id);
      setItems((prev) => prev.map((x) => (x.id === n.id ? res.data : x)));
      setRefreshKey((k) => k + 1);
    } catch { /* keep UI stable */ }
  }, []);

  const handleDelete = useCallback(async (n) => {
    try {
      await deleteNotification(n.id);
      setItems((prev) => prev.filter((x) => x.id !== n.id));
      setRefreshKey((k) => k + 1);
    } catch { /* keep UI stable */ }
  }, []);

  const handleNavigate = useCallback((link, n) => {
    if (n && !n.is_read) handleRead(n);
    if (link) navigate(link);
  }, [handleRead, navigate]);

  return (
    <div className="glass-card p-6">
      <div className="flex items-center justify-between gap-4">
        <div>
          <h2 className="text-base font-semibold text-slate-100">Recent Alerts</h2>
          <p className="mt-1 text-xs text-slate-400">Latest notifications for your account.</p>
        </div>
        <Link to="/notifications" className="text-xs font-medium text-cyan-300 hover:text-cyan-200">View all</Link>
      </div>

      <div className="mt-4 grid grid-cols-3 gap-3">
        <div className="rounded-lg border border-slate-700/50 bg-navy-900/40 p-3">
          <div className="flex items-center gap-2 text-xs text-slate-400"><Bell size={13} className="text-cyan-300" />Unread</div>
          <p className="mt-1 text-xl font-semibold text-slate-100">{summary.unread_count}</p>
        </div>
        <div className="rounded-lg border border-rose-400/20 bg-rose-500/5 p-3">
          <div className="flex items-center gap-2 text-xs text-slate-400"><AlertTriangle size={13} className="text-rose-300" />Critical</div>
          <p className="mt-1 text-xl font-semibold text-rose-200">{summary.critical_unread_count}</p>
        </div>
        <div className="rounded-lg border border-orange-400/20 bg-orange-500/5 p-3">
          <div className="flex items-center gap-2 text-xs text-slate-400"><AlertTriangle size={13} className="text-orange-300" />High</div>
          <p className="mt-1 text-xl font-semibold text-orange-200">{summary.high_unread_count}</p>
        </div>
      </div>

      <div className="mt-4 space-y-3">
        {loading && <div className="flex items-center gap-2 text-sm text-slate-400"><Loader2 size={16} className="animate-spin text-cyan-300" /> Loading alerts...</div>}
        {!loading && error && <p className="text-sm text-rose-300">{error}</p>}
        {!loading && !error && items.length === 0 && <p className="text-sm text-slate-500">No alerts yet.</p>}
        {!loading && !error && items.map((n) => (
          <NotificationItem
            key={n.id}
            notification={n}
            compact
            onRead={handleRead}
            onDelete={handleDelete}
            onNavigate={handleNavigate}
          />
        ))}
      </div>
    </div>
  );
}
