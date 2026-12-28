import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Loader2, LogIn, LogOut, Menu, Bell, Search, ShieldCheck } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import {
  deleteNotification,
  getUnreadNotificationCount,
  listNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from '../../services/api';
import NotificationDropdown from '../notifications/NotificationDropdown';

export default function Topbar({ title, subtitle, onMenuClick }) {
  const { user, isAuthenticated, isStaff, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [signingOut, setSigningOut] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [unreadCount, setUnreadCount] = useState(0);
  const [notifications, setNotifications] = useState([]);
  const [notifLoading, setNotifLoading] = useState(false);
  const [notifError, setNotifError] = useState(null);
  const [searchTerm, setSearchTerm] = useState('');
  const notifRef = useRef(null);

  const handleLogout = async () => {
    setSigningOut(true);
    try {
      await logout();
      navigate('/', { replace: true });
    } finally {
      setSigningOut(false);
    }
  };

  const loadNotifications = useCallback(async ({ silent = false } = {}) => {
    if (!isAuthenticated) {
      setUnreadCount(0);
      setNotifications([]);
      return;
    }
    if (!silent) setNotifLoading(true);
    setNotifError(null);
    try {
      const [countRes, listRes] = await Promise.all([
        getUnreadNotificationCount(),
        listNotifications({ page_size: 6 }),
      ]);
      setUnreadCount(countRes.data?.unread_count ?? 0);
      const data = listRes.data;
      setNotifications(Array.isArray(data?.results) ? data.results : Array.isArray(data) ? data : []);
    } catch (err) {
      if (!silent) setNotifError(err?.response?.data?.detail || 'Unable to load notifications.');
    } finally {
      if (!silent) setNotifLoading(false);
    }
  }, [isAuthenticated]);

  useEffect(() => {
    loadNotifications();
  }, [loadNotifications]);

  // Lightweight real-time update: poll while authenticated and tab visible.
  useEffect(() => {
    if (!isAuthenticated) return undefined;
    const tick = () => {
      if (document.visibilityState === 'visible') loadNotifications({ silent: true });
    };
    const id = window.setInterval(tick, 30000);
    window.addEventListener('focus', tick);
    document.addEventListener('visibilitychange', tick);
    return () => {
      window.clearInterval(id);
      window.removeEventListener('focus', tick);
      document.removeEventListener('visibilitychange', tick);
    };
  }, [isAuthenticated, loadNotifications]);

  useEffect(() => {
    if (!notifOpen) return undefined;
    const onDown = (e) => {
      if (notifRef.current && !notifRef.current.contains(e.target)) setNotifOpen(false);
    };
    document.addEventListener('mousedown', onDown);
    return () => document.removeEventListener('mousedown', onDown);
  }, [notifOpen]);

  const handleRead = async (n) => {
    try {
      const res = await markNotificationRead(n.id);
      setNotifications((prev) => prev.map((x) => (x.id === n.id ? res.data : x)));
      setUnreadCount((c) => Math.max(0, c - (n.is_read ? 0 : 1)));
    } catch { /* noop */ }
  };
  const handleReadAll = async () => {
    try {
      await markAllNotificationsRead();
      setNotifications((prev) => prev.map((x) => ({ ...x, is_read: true })));
      setUnreadCount(0);
    } catch { /* noop */ }
  };
  const handleDelete = async (n) => {
    try {
      await deleteNotification(n.id);
      setNotifications((prev) => prev.filter((x) => x.id !== n.id));
      if (!n.is_read) setUnreadCount((c) => Math.max(0, c - 1));
    } catch { /* noop */ }
  };
  const handleNavigate = (link, n) => {
    if (n && !n.is_read) handleRead(n);
    if (link) navigate(link);
  };

  const handleSearch = (event) => {
    event.preventDefault();
    const query = searchTerm.trim();
    navigate(query ? `/intelligence?search=${encodeURIComponent(query)}` : '/intelligence');
  };

  const initials = (user?.username || 'G').slice(0, 1).toUpperCase();

  return (
    <header className="sticky top-0 z-20 border-b border-slate-700/50 bg-navy-950/80 backdrop-blur">
      <div className="flex items-center justify-between gap-4 px-4 py-4 sm:px-6 lg:px-8">
        <div className="flex items-center gap-3">
          <button
            className="rounded-md p-2 text-slate-300 hover:bg-navy-700 hover:text-slate-100 lg:hidden"
            onClick={onMenuClick}
            aria-label="Open menu"
          >
            <Menu size={20} />
          </button>
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-slate-100">{title}</h1>
            {subtitle && <p className="mt-0.5 text-sm text-slate-400">{subtitle}</p>}
          </div>
        </div>

        <div className="flex items-center gap-2 sm:gap-3">
          <form
            onSubmit={handleSearch}
            role="search"
            className="hidden items-center gap-2 rounded-lg border border-slate-700/60 bg-navy-800/70 px-3 py-1.5 text-sm text-slate-400 md:flex"
          >
            <Search size={16} className="shrink-0" />
            <input
              type="search"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search indicators..."
              aria-label="Search indicators"
              className="w-40 bg-transparent text-sm text-slate-100 placeholder-slate-500 outline-none lg:w-48"
            />
          </form>
          <div className="relative" ref={notifRef}>
            <button
              type="button"
              onClick={() => {
                if (!isAuthenticated) {
                  navigate('/login', { state: { from: location } });
                  return;
                }
                const next = !notifOpen;
                setNotifOpen(next);
                if (next) loadNotifications();
              }}
              className="relative rounded-lg border border-slate-700/60 bg-navy-800/70 p-2 text-slate-300 hover:text-cyan-300"
              aria-label="Notifications"
              aria-haspopup="menu"
              aria-expanded={notifOpen}
            >
              <Bell size={18} />
              {unreadCount > 0 && (
                <span className="absolute -right-1 -top-1 flex min-h-[18px] min-w-[18px] items-center justify-center rounded-full bg-rose-500 px-1 text-[10px] font-semibold text-white">
                  {unreadCount > 99 ? '99+' : unreadCount}
                </span>
              )}
            </button>
            <NotificationDropdown
              open={notifOpen && isAuthenticated}
              loading={notifLoading}
              error={notifError}
              notifications={notifications}
              onRead={handleRead}
              onReadAll={handleReadAll}
              onDelete={handleDelete}
              onNavigate={handleNavigate}
              onClose={() => setNotifOpen(false)}
            />
          </div>

          {isAuthenticated ? (
            <div className="flex items-center gap-2 rounded-lg border border-slate-700/60 bg-navy-800/70 px-2.5 py-1.5">
              <div className="relative flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-cyan-400/30 to-blue-500/30 text-sm font-semibold text-cyan-200 ring-1 ring-cyan-400/30">
                {initials}
                <span className="absolute -bottom-0.5 -right-0.5 h-2.5 w-2.5 rounded-full border-2 border-navy-800 bg-emerald-400" />
              </div>
              <div className="hidden leading-tight sm:block">
                <p className="max-w-[140px] truncate text-xs font-semibold text-slate-100" title={user.username}>
                  {user.username}
                </p>
                <span
                  className={`inline-flex items-center gap-1 text-[10px] font-medium ${
                    isStaff ? 'text-cyan-300' : 'text-slate-400'
                  }`}
                >
                  {isStaff && <ShieldCheck size={10} />}
                  {isStaff ? 'Staff' : 'Analyst'}
                </span>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                disabled={signingOut}
                aria-label="Sign out"
                title="Sign out"
                className="ml-1 inline-flex items-center gap-1.5 rounded-md border border-slate-700/70 bg-navy-900/70 px-2 py-1.5 text-xs font-medium text-slate-300 transition-colors hover:border-rose-400/40 hover:text-rose-200 disabled:opacity-50"
              >
                {signingOut ? <Loader2 size={14} className="animate-spin" /> : <LogOut size={14} />}
                <span className="hidden md:inline">{signingOut ? 'Signing out...' : 'Sign out'}</span>
              </button>
            </div>
          ) : (
            <Link
              to="/login"
              state={{ from: location }}
              className="inline-flex items-center gap-2 rounded-lg bg-cyan-500/15 px-3 py-2 text-xs font-semibold text-cyan-200 ring-1 ring-cyan-400/30 transition-colors hover:bg-cyan-500/25"
            >
              <LogIn size={15} /> Sign in
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}
