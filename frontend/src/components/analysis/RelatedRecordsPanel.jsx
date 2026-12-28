import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { FileText, Link2, Loader2, Network } from 'lucide-react';
import { getActivityTimeline, getRelationshipGraph } from '../../services/api';

function detailLink(node) {
  if (node.type === 'actor') return `/actors/${node.id.split(':')[1]}`;
  if (node.type === 'indicator') return `/intelligence/${node.id.split(':')[1]}`;
  return null;
}

export default function RelatedRecordsPanel({ entityType, entityId }) {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [connections, setConnections] = useState({
    actors: [],
    indicators: [],
    evidence: [],
    activities: [],
    edges: [],
  });

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    const filter = { [entityType]: Number(entityId) };
    Promise.all([
      getRelationshipGraph(filter),
      getActivityTimeline({ ...filter, include_indicators: true, include_evidence: true }),
    ])
      .then(([graphRes, timelineRes]) => {
        if (!active) return;
        const nodes = graphRes.data?.nodes || [];
        const edges = graphRes.data?.edges || [];
        const events = timelineRes.data?.results || [];
        const unique = (list) => {
          const map = new Map();
          list.forEach((item) => map.set(item.id, item));
          return [...map.values()];
        };

        const actorRefs = [];
        const indicatorRefs = [];
        const evidenceRefs = [];
        const activityRefs = [];

        edges.forEach((edge) => {
          const from = nodes.find((n) => n.id === edge.source);
          const to = nodes.find((n) => n.id === edge.target);
          [from, to].forEach((node) => {
            if (!node || node.id.startsWith(`${entityType}:`)) return;
            if (node.type === 'actor') actorRefs.push(node);
            if (node.type === 'indicator') indicatorRefs.push(node);
            if (node.type === 'evidence') evidenceRefs.push(node);
            if (node.type === 'activity') activityRefs.push(node);
          });
          if (edge.evidence) evidenceRefs.push({ ...edge.evidence, id: edge.evidence.id || edge.evidence_id });
        });

        events.forEach((event) => {
          const related = event.related || {};
          (related.actors || []).forEach((a) => actorRefs.push({ id: `actor:${a.id}`, type: 'actor', label: a.name }));
          (related.indicators || []).forEach((i) =>
            indicatorRefs.push({ id: `indicator:${i.id}`, type: 'indicator', label: i.value, indicator_type: i.indicator_type })
          );
          (related.evidence || []).forEach((e) =>
            evidenceRefs.push({
              id: e.id || e.title,
              label: e.title,
              data_classification: e.data_classification,
            })
          );
          (related.activities || []).forEach((a) =>
            activityRefs.push({ id: `activity:${a.id}`, label: a.title, activity_type: a.activity_type })
          );
        });

        setConnections({
          actors: unique(actorRefs).filter((x) => x.type === 'actor'),
          indicators: unique(indicatorRefs).filter((x) => x.type === 'indicator'),
          evidence: unique(evidenceRefs),
          activities: unique(activityRefs),
          edges,
        });
      })
      .catch((err) => {
        if (!active) return;
        setError(err?.response?.data?.detail || 'Unable to load related records.');
      })
      .finally(() => active && setLoading(false));
    return () => { active = false; };
  }, [entityType, entityId]);

  const total = connections.actors.length + connections.indicators.length
    + connections.evidence.length + connections.activities.length;

  return (
    <div className="glass-card p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="section-title">Related Actors, Indicators &amp; Evidence</h3>
          <p className="mt-1 text-sm text-slate-400">
            Drawn from the same recorded associations used by the relationship graph and intelligence timeline.
          </p>
        </div>
        {!loading && !error && (
          <span className="rounded-full bg-cyan-400/10 px-2.5 py-1 text-xs text-cyan-200 ring-1 ring-cyan-400/20">
            {total} linked item{total === 1 ? '' : 's'}
          </span>
        )}
      </div>

      {loading && (
        <div className="mt-4 flex items-center gap-2 text-sm text-slate-400">
          <Loader2 size={16} className="animate-spin text-cyan-300" /> Loading related records...
        </div>
      )}
      {!loading && error && <p className="mt-4 text-sm text-rose-300">{error}</p>}
      {!loading && !error && total === 0 && (
        <p className="mt-4 text-sm text-slate-500">No recorded associations for this {entityType} yet.</p>
      )}

      {!loading && !error && total > 0 && (
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          {connections.actors.length > 0 && (
            <section className="rounded-lg border border-slate-700/50 bg-navy-900/40 p-4">
              <h4 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                <Network size={14} className="text-cyan-300" /> Related Actors ({connections.actors.length})
              </h4>
              <ul className="mt-3 space-y-2 text-sm">
                {connections.actors.map((item) => {
                  const link = detailLink(item);
                  return (
                    <li key={item.id} className="flex items-center justify-between gap-2 border-b border-slate-800/70 pb-2">
                      <span className="truncate text-slate-200" title={item.label}>{item.label}</span>
                      {link && <Link to={link} className="shrink-0 text-xs text-cyan-300 hover:text-cyan-200">Open</Link>}
                    </li>
                  );
                })}
              </ul>
            </section>
          )}

          {connections.indicators.length > 0 && (
            <section className="rounded-lg border border-slate-700/50 bg-navy-900/40 p-4">
              <h4 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                <Link2 size={14} className="text-cyan-300" /> Related Indicators ({connections.indicators.length})
              </h4>
              <ul className="mt-3 space-y-2 text-sm">
                {connections.indicators.map((item) => {
                  const link = detailLink(item);
                  return (
                    <li key={item.id} className="flex items-center justify-between gap-2 border-b border-slate-800/70 pb-2">
                      <span className="truncate text-slate-200" title={item.label}>{item.label}</span>
                      {link && <Link to={link} className="shrink-0 text-xs text-cyan-300 hover:text-cyan-200">Open</Link>}
                    </li>
                  );
                })}
              </ul>
            </section>
          )}

          {connections.evidence.length > 0 && (
            <section className="rounded-lg border border-slate-700/50 bg-navy-900/40 p-4">
              <h4 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                <FileText size={14} className="text-cyan-300" /> Supporting Evidence ({connections.evidence.length})
              </h4>
              <ul className="mt-3 space-y-2 text-sm">
                {connections.evidence.map((item) => (
                  <li key={item.id} className="flex items-center justify-between gap-2 border-b border-slate-800/70 pb-2">
                    <span className="truncate text-slate-200" title={item.label}>{item.label}</span>
                    {item.data_classification && (
                      <span className="shrink-0 rounded bg-slate-700/50 px-1.5 py-0.5 text-[10px] uppercase text-slate-400">
                        {item.data_classification}
                      </span>
                    )}
                  </li>
                ))}
              </ul>
            </section>
          )}

          {connections.activities.length > 0 && (
            <section className="rounded-lg border border-slate-700/50 bg-navy-900/40 p-4">
              <h4 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                <FileText size={14} className="text-cyan-300" /> Related Activities ({connections.activities.length})
              </h4>
              <ul className="mt-3 space-y-2 text-sm">
                {connections.activities.map((item) => (
                  <li key={item.id} className="truncate border-b border-slate-800/70 pb-2 text-slate-200" title={item.label}>
                    {item.label}
                  </li>
                ))}
              </ul>
            </section>
          )}
        </div>
      )}

      <p className="mt-4 text-xs text-slate-500">
        Recorded associations only; not proof of identity or attribution. Analyst review is required.
      </p>
    </div>
  );
}
