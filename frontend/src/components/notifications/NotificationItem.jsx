import { Bell, FileText, Link2, ShieldAlert, Trash2, UserSearch, Check } from 'lucide-react';

const severityStyles = {
  critical: 'text-rose-300 bg-rose-500/10 border-rose-400/30',
  high: 'text-orange-300 bg-orange-500/10 border-orange-400/30',
  medium: 'text-amber-300 bg-amber-500/10 border-amber-400/30',
  low: 'text-sky-300 bg-sky-500/10 border-sky-400/30',
  info: 'text-cyan-300 bg-cyan-500/10 border-cyan-400/30',
};

const typeIcons = {
  indicator: Link2,
  evidence: FileText,
  risk: ShieldAlert,
  investigation: UserSearch,
  system: Bell,
};

export function notificationLink(n) {
  if (n.related_case) return `/cases/${n.related_case}`;
  if (n.related_actor) return `/actors/${n.related_actor}`;
  if (n.related_indicator) return `/intelligence/${n.related_indicator}`;
  return null;
}

export function formatWhen(value) {
  if (!value) return '';
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return '';
  return d.toLocaleString();
}

export default function NotificationItem({ notification: n, compact = false, onRead, onDelete, onNavigate }) {
  const Icon = typeIcons[n.alert_type] || Bell;
  const sev = severityStyles[n.severity] || severityStyles.info;
  const link = notificationLink(n);

  return (
    <div className={`rounded-lg border ${n.is_read ? 'border-slate-700/40 bg-navy-900/30' : 'border-slate-600/60 bg-navy-800/60'} p-3`}>
      <div className="flex items-start gap-3">
        <div className={`mt-0.5 rounded-md border p-1.5 ${sev}`}>
          <Icon size={15} />
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex items-start justify-between gap-2">
            <div className="min-w-0">
              <p className={`text-sm font-medium ${n.is_read ? 'text-slate-300' : 'text-slate-100'}`}>{n.title}</p>
              <p className={`mt-1 text-xs text-slate-400 ${compact ? 'line-clamp-2' : ''}`}>{n.message}</p>
            </div>
            {!n.is_read && <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-cyan-400" aria-label="Unread" />}
          </div>
          <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
            <span className={`rounded px-1.5 py-0.5 uppercase ${sev}`}>{n.severity}</span>
            <span className="rounded bg-slate-700/40 px-1.5 py-0.5 uppercase text-slate-400">{n.alert_type}</span>
            <span>{formatWhen(n.created_at)}</span>
          </div>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            {link && (
              <button type="button" onClick={() => onNavigate?.(link, n)} className="text-xs text-cyan-300 hover:text-cyan-200">
                View related
              </button>
            )}
            {!n.is_read && (
              <button type="button" onClick={() => onRead?.(n)} className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-slate-200">
                <Check size={12} /> Mark read
              </button>
            )}
            <button type="button" onClick={() => onDelete?.(n)} className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-rose-300">
              <Trash2 size={12} /> Delete
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
