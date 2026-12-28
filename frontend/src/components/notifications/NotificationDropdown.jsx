import { Link } from 'react-router-dom';
import { Bell, CheckCheck, Loader2 } from 'lucide-react';
import NotificationItem from './NotificationItem';

export default function NotificationDropdown({
  open,
  loading,
  error,
  notifications,
  onRead,
  onReadAll,
  onDelete,
  onNavigate,
  onClose,
}) {
  if (!open) return null;

  return (
    <div className="absolute right-0 top-full z-30 mt-2 w-[360px] max-w-[calc(100vw-2rem)] rounded-xl border border-slate-700/70 bg-navy-900/95 p-3 shadow-2xl backdrop-blur">
      <div className="mb-3 flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-100">
          <Bell size={15} className="text-cyan-300" />
          Notifications
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={onReadAll}
            className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-cyan-300"
          >
            <CheckCheck size={13} /> Mark all read
          </button>
        </div>
      </div>

      {loading && (
        <div className="flex items-center gap-2 py-6 text-sm text-slate-400">
          <Loader2 size={16} className="animate-spin text-cyan-300" /> Loading notifications...
        </div>
      )}
      {!loading && error && <p className="py-4 text-sm text-rose-300">{error}</p>}
      {!loading && !error && notifications.length === 0 && (
        <p className="py-6 text-center text-sm text-slate-500">No notifications yet.</p>
      )}
      {!loading && !error && notifications.length > 0 && (
        <div className="max-h-96 space-y-2 overflow-y-auto pr-1">
          {notifications.slice(0, 6).map((n) => (
            <NotificationItem
              key={n.id}
              notification={n}
              compact
              onRead={onRead}
              onDelete={onDelete}
              onNavigate={(link, item) => {
                onNavigate?.(link, item);
                onClose?.();
              }}
            />
          ))}
        </div>
      )}

      <div className="mt-3 border-t border-slate-700/50 pt-3 text-right">
        <Link
          to="/notifications"
          onClick={onClose}
          className="text-xs font-medium text-cyan-300 hover:text-cyan-200"
        >
          View all notifications
        </Link>
      </div>
    </div>
  );
}
