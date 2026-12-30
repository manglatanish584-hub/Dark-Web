import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  CalendarClock,
  Loader2,
  RefreshCw,
  Tag,
} from 'lucide-react';
import { getActivityTimeline } from '../../services/api';

const EVENT_TYPES = [
  { value: '', label: 'All events' },
  { value: 'activity', label: 'Activity' },
  { value: 'indicator_first_seen', label: 'Indicator first seen' },
  { value: 'indicator_last_seen', label: 'Indicator last seen' },
  { value: 'evidence_collected', label: 'Evidence collected' },
];

const EVENT_TYPE_STYLES = {
  activity: 'bg-amber-500/10 text-amber-300 ring-amber-400/20',
  indicator_first_seen: 'bg-blue-500/10 text-blue-300 ring-blue-400/20',
  indicator_last_seen: 'bg-indigo-500/10 text-indigo-300 ring-indigo-400/20',
  evidence_collected: 'bg-violet-500/10 text-violet-300 ring-violet-400/20',
};

const formatEventType = (type) => (type || '').replace(/_/g, ' ');

function RelatedGroup({ label, items, renderItem }) {
  if (!items || !items.length) return null;
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      <span className="text-xs text-slate-500">{label}:</span>
      {items.map((item, index) => (
        <span
          key={`${label}-${item?.id ?? item}-${index}`}
          className="inline-flex max-w-[260px] items-center gap-1 rounded-md border border-slate-700/60 bg-navy-900/70 px-2 py-0.5 text-xs text-slate-300"
          title={renderItem.title}
        >
          <span className="truncate">{renderItem.text}</span>
        </span>
      ))}
    </div>
  );
}

function EventReferences({ related }) {
  if (!related) return null;
  const groups = [
    {
      label: 'Activities',
      items: related.activities,
      renderItem: (item) => ({
        text: item.title,
        title: `Activity #${item.id} (${item.activity_type}): ${item.title}`,
      }),
    },
    {
      label: 'Actors',
      items: related.actors,
      renderItem: (item) => ({
        text: item.name,
        title: `Actor #${item.id}: ${item.name}`,
      }),
    },
    {
      label: 'Indicators',
      items: related.indicators,
      renderItem: (item) => ({
        text: `${item.indicator_type}: ${item.value}`,
        title: `Indicator #${item.id} (${item.indicator_type}): ${item.value}`,
      }),
    },
    {
      label: 'Evidence',
      items: related.evidence,
      renderItem: (item) => ({
        text: `${item.title} [${item.data_classification}]`,
        title: `${item.id} • ${item.title} • ${item.source_name || 'Unknown source'} • ${item.data_classification}`,
      }),
    },
    {
      label: 'Relationships',
      items: related.relationships,
      renderItem: (item) => ({
        text: `Relationship #${item}`,
        title: `Relationship #${item}`,
      }),
    },
  ];

  const hasAnything = groups.some((group) => group.items?.length) || related.activity_type;
  if (!hasAnything) return null;

  return (
    <div className="mt-3 space-y-1.5 border-t border-slate-700/40 pt-2.5">
      {related.activity_type && (
        <div className="flex flex-wrap items-center gap-1.5 text-xs text-slate-500">
          <Tag size={12} /> Activity type: <span className="text-slate-300">{related.activity_type}</span>
        </div>
      )}
      {groups.map((group) => (
        <RelatedGroup
          key={group.label}
          label={group.label}
          items={group.items}
          renderItem={group.renderItem}
        />
      ))}
    </div>
  );
}

export default function ActivityTimeline() {
  const [eventType, setEventType] = useState('');
  const [refreshKey, setRefreshKey] = useState(0);
  const [payload, setPayload] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const reload = useCallback(() => setRefreshKey((key) => key + 1), []);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);

    const params = { ordering: 'date' };
    if (eventType) params.event_type = eventType;

    getActivityTimeline(params)
      .then((response) => {
        if (!cancelled) setPayload(response.data);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err?.response?.data?.detail || err?.message || 'Failed to load activity timeline.');
          setPayload(null);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [eventType, refreshKey]);

  const events = useMemo(
    () =>
      [...(payload?.results || [])].sort((a, b) =>
        String(a.date).localeCompare(String(b.date))
      ),
    [payload]
  );

  return (
    <div className="glass-card overflow-hidden">
      <div className="flex flex-col gap-3 border-b border-slate-700/50 px-5 py-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <CalendarClock size={18} className="text-cyan-300" />
            <h2 className="section-title">Activity Timeline</h2>
          </div>
          <p className="mt-1 text-sm text-slate-400">
            Chronological events from <span className="font-mono text-xs text-cyan-300">GET /api/intelligence/timeline/</span>
            {' '}• dates normalized to YYYY-MM-DD
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs text-slate-400">
          <span>
            Events: <strong className="text-slate-200">{loading ? '—' : payload?.count ?? events.length}</strong>
          </span>
          <button
            type="button"
            onClick={reload}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/70 bg-navy-900/80 px-2.5 py-1.5 font-medium text-slate-300 transition-colors hover:border-cyan-400/40 hover:text-cyan-300 disabled:opacity-40"
            title="Reload timeline"
          >
            <RefreshCw size={13} className={loading ? 'animate-spin' : ''} /> Refresh
          </button>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2 border-b border-slate-700/40 bg-navy-900/40 px-5 py-3">
        <span className="mr-1 text-xs text-slate-500">Event type:</span>
        {EVENT_TYPES.map((option) => (
          <button
            key={option.value || 'all'}
            type="button"
            onClick={() => setEventType(option.value)}
            className={`rounded-full px-3 py-1 text-xs font-medium transition-colors ${
              eventType === option.value
                ? 'bg-cyan-400/15 text-cyan-200 ring-1 ring-cyan-400/40'
                : 'bg-navy-800/70 text-slate-400 ring-1 ring-slate-700/60 hover:text-slate-200'
            }`}
          >
            {option.label}
          </button>
        ))}
      </div>

      <div className="border-b border-amber-400/20 bg-amber-400/5 px-5 py-2.5 text-xs text-amber-200/90">
        <strong>Possible associations only — not confirmed attribution.</strong>{' '}
        {payload?.disclaimer || 'Timeline entries are public/fictional associations requiring analyst review; they are not proof of identity or attribution.'}
      </div>

      <div className="p-5">
        {loading ? (
          <div className="flex flex-col items-center justify-center gap-2 py-12 text-slate-400">
            <Loader2 size={22} className="animate-spin text-cyan-300" />
            <span className="text-sm">Loading activity timeline...</span>
          </div>
        ) : error ? (
          <div className="flex flex-col items-center justify-center gap-3 py-12 text-center">
            <AlertTriangle size={24} className="text-rose-400" />
            <div>
              <p className="text-sm font-medium text-rose-300">Unable to load activity timeline</p>
              <p className="mt-1 text-xs text-slate-400">{error}</p>
            </div>
            <button
              type="button"
              onClick={reload}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/70 bg-navy-900/80 px-2.5 py-1.5 text-xs font-medium text-slate-300 hover:border-cyan-400/40 hover:text-cyan-300"
            >
              <RefreshCw size={14} /> Retry
            </button>
          </div>
        ) : !events.length ? (
          <div className="flex flex-col items-center justify-center gap-2 py-12 text-slate-400">
            <CalendarClock size={24} className="text-slate-500" />
            <p className="text-sm font-medium text-slate-300">No timeline events for this filter</p>
            <p className="text-xs text-slate-500">Try another event type or load fictional sample records.</p>
          </div>
        ) : (
          <ol className="relative space-y-4 border-l border-slate-700/60 pl-5 sm:pl-6">
            {events.map((event) => (
              <li key={event.id} className="relative">
                <span className="absolute -left-[27px] top-1.5 h-3 w-3 rounded-full border-2 border-cyan-400 bg-navy-950 sm:-left-[31px]" />
                <div className="rounded-lg border border-slate-700/50 bg-navy-800/50 p-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <time className="font-mono text-xs font-semibold text-cyan-300">{event.date}</time>
                    <span
                      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ${
                        EVENT_TYPE_STYLES[event.event_type] || 'bg-slate-500/10 text-slate-300 ring-slate-400/20'
                      }`}
                    >
                      {formatEventType(event.event_type)}
                    </span>
                    {event.data_classification && (
                      <span className="rounded-full bg-violet-500/10 px-2 py-0.5 text-xs text-violet-300 ring-1 ring-violet-400/20">
                        {event.data_classification}
                      </span>
                    )}
                  </div>
                  <h3 className="mt-2 break-words text-sm font-semibold text-slate-100">{event.title}</h3>
                  {event.description && (
                    <p className="mt-1 break-words text-xs leading-relaxed text-slate-400">{event.description}</p>
                  )}
                  <EventReferences related={event.related} />
                </div>
              </li>
            ))}
          </ol>
        )}
      </div>
    </div>
  );
}
