import {
  Activity,
  AlertTriangle,
  Calendar,
  Download,
  FileText,
  Fingerprint,
  Link2,
  Loader2,
  Printer,
  ShieldAlert,
  Trash2,
  X,
} from 'lucide-react';

const TYPE_LABELS = {
  entity_summary: 'Entity Summary',
  activity_summary: 'Activity Summary',
  full_snapshot: 'Full Snapshot',
};

function Section({ icon: Icon, title, count, children }) {
  return (
    <section className="rounded-lg border border-slate-700/50 bg-navy-900/40 p-4">
      <div className="flex items-center justify-between gap-2 border-b border-slate-700/40 pb-2.5">
        <div className="flex items-center gap-2">
          <Icon size={16} className="text-cyan-300" />
          <h3 className="text-sm font-semibold text-slate-100">{title}</h3>
        </div>
        <span className="rounded-full bg-cyan-400/10 px-2 py-0.5 font-mono text-xs text-cyan-200 ring-1 ring-cyan-400/20">
          {count ?? 0}
        </span>
      </div>
      <div className="mt-3">{children}</div>
    </section>
  );
}

function EmptySection({ message }) {
  return <p className="text-xs text-slate-500">{message}</p>;
}

function MetaChips({ items }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {items.filter(Boolean).map(({ label, value, tone = 'slate' }) => (
        <span
          key={label}
          className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs ring-1 ${
            tone === 'violet'
              ? 'bg-violet-500/10 text-violet-200 ring-violet-400/20'
              : tone === 'amber'
                ? 'bg-amber-500/10 text-amber-200 ring-amber-400/20'
                : 'bg-navy-800/80 text-slate-300 ring-slate-700/60'
          }`}
        >
          <span className="text-slate-500">{label}:</span>
          <span>{value}</span>
        </span>
      ))}
    </div>
  );
}

function formatDate(value) {
  if (!value) return '—';
  return String(value).replace('T', ' ').slice(0, 19);
}

export default function ReportPreview({
  report,
  saved = false,
  onExport,
  onPrint,
  onDelete,
  onClose,
  exporting = false,
  deleting = false,
}) {
  if (!report) return null;

  const data = report.report_data || report;
  const disclaimer = data.disclaimer || report.disclaimer;
  const summary = data.summary || {};
  const similarity = data.similarity_findings;
  const graph = data.graph;
  const timeline = data.timeline;
  const title = data.title || report.title || 'Untitled Report';

  const actions = [
    {
      key: 'export',
      label: exporting ? 'Exporting...' : 'Export JSON',
      icon: exporting ? Loader2 : Download,
      onClick: onExport,
      disabled: exporting,
      className:
        'border border-cyan-400/40 bg-cyan-500/15 text-cyan-200 hover:bg-cyan-500/25',
    },
    {
      key: 'print',
      label: 'Print / Save PDF',
      icon: Printer,
      onClick: onPrint,
      className:
        'border border-slate-600/70 bg-navy-800/80 text-slate-200 hover:border-blue-400/50 hover:text-blue-200',
    },
  ];
  if (saved && onDelete) {
    actions.push({
      key: 'delete',
      label: deleting ? 'Deleting...' : 'Delete',
      icon: deleting ? Loader2 : Trash2,
      onClick: onDelete,
      disabled: deleting,
      className:
        'border border-rose-400/30 bg-rose-500/10 text-rose-200 hover:bg-rose-500/20',
    });
  }

  return (
    <div className="report-print-area glass-card overflow-hidden">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-700/50 p-5">
        <div>
          <div className="flex items-center gap-2">
            <FileText size={18} className="text-cyan-300" />
            <h2 className="section-title">{title}</h2>
            {saved ? (
              <span className="rounded-full bg-emerald-500/10 px-2 py-0.5 text-xs text-emerald-300 ring-1 ring-emerald-400/20">
                Saved #{report.id}
              </span>
            ) : (
              <span className="rounded-full bg-amber-500/10 px-2 py-0.5 text-xs text-amber-200 ring-1 ring-amber-400/20">
                Unsaved preview
              </span>
            )}
          </div>
          <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-400">
            <span className="inline-flex items-center gap-1">
              <Calendar size={13} /> Generated:{' '}
              <span className="font-mono text-cyan-300">
                {formatDate(data.generated_at || report.created_at)}
              </span>
            </span>
            {data.generated_by && <span>By: {data.generated_by}</span>}
            <span>Type: {TYPE_LABELS[data.report_type || report.report_type] || data.report_type}</span>
          </p>
        </div>
        <div className="no-print flex flex-wrap items-center gap-2">
          {actions.map(({ key, label, icon: Icon, onClick, disabled, className }) => (
            <button
              key={key}
              type="button"
              onClick={onClick}
              disabled={disabled}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition-colors disabled:opacity-50 ${className}`}
            >
              <Icon size={14} className={disabled ? 'animate-spin' : ''} /> {label}
            </button>
          ))}
          {onClose && (
            <button
              type="button"
              onClick={onClose}
              aria-label="Close report preview"
              className="rounded-lg border border-slate-700/70 bg-navy-900/70 p-1.5 text-slate-400 hover:text-slate-100"
            >
              <X size={16} />
            </button>
          )}
        </div>
      </div>

      <div className="border-b border-amber-400/25 bg-amber-400/5 px-5 py-3 text-xs leading-relaxed text-amber-200/95">
        <div className="flex items-start gap-2">
          <ShieldAlert size={16} className="mt-0.5 shrink-0 text-amber-300" />
          <div>
            <strong className="font-semibold">Non-attribution disclaimer.</strong>{' '}
            {disclaimer || 'Similarity scores and graph connections are possible associations only, not confirmed attribution.'}
          </div>
        </div>
      </div>

      <div className="space-y-4 p-5">
        {(data.description || report.description) && (
          <p className="text-sm text-slate-300">{data.description || report.description}</p>
        )}

        <MetaChips
          items={[
            { label: 'Classification', value: data.data_classification || report.data_classification, tone: 'violet' },
            {
              label: 'Evidence',
              value: data.all_evidence_simulated ? 'Fictional / simulated only' : 'Public / simulated records',
              tone: data.all_evidence_simulated ? 'violet' : 'slate',
            },
            { label: 'Analyst review', value: data.requires_analyst_review ? 'Required' : 'N/A', tone: 'amber' },
          ]}
        />

        {Object.keys(data.scope || {}).length > 0 && (
          <div className="rounded-lg border border-slate-700/40 bg-navy-900/30 p-3">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Report scope</p>
            <div className="mt-2">
              <MetaChips
                items={Object.entries(data.scope).map(([key, value]) => ({
                  label: key,
                  value: String(value),
                }))}
              />
            </div>
          </div>
        )}

        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
          {[
            ['Actors', summary.actor_count],
            ['Indicators', summary.indicator_count],
            ['Activities', summary.activity_count],
            ['Evidence', summary.evidence_count],
            ['Relationships', summary.relationship_count],
            ['Similarity findings', summary.similarity_finding_count],
          ].map(([label, count]) => (
            <div
              key={label}
              className="rounded-lg border border-slate-700/50 bg-navy-800/50 px-3 py-2 text-center"
            >
              <p className="font-mono text-lg font-semibold text-cyan-300">{count ?? 0}</p>
              <p className="text-[11px] text-slate-400">{label}</p>
            </div>
          ))}
        </div>

        <div className="grid gap-4 xl:grid-cols-2">
          <Section icon={Fingerprint} title="Threat Actors" count={data.actors?.length}>
            {data.actors?.length ? (
              <ul className="space-y-2.5">
                {data.actors.map((actor) => (
                  <li key={actor.id} className="rounded-md border border-slate-700/40 bg-navy-800/40 p-3 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-slate-100">#{actor.id} {actor.name}</span>
                      <span className="text-cyan-300">{actor.confidence_level}</span>
                    </div>
                    {actor.aliases && <p className="mt-1 text-slate-400">Aliases: {actor.aliases}</p>}
                    {actor.description && <p className="mt-1 text-slate-400">{actor.description}</p>}
                    <p className="mt-1.5 font-mono text-[11px] text-slate-500">
                      {actor.node_id} • indicators: {actor.related_indicator_ids?.join(', ') || 'none'} •
                      activities: {actor.related_activity_ids?.join(', ') || 'none'} •
                      evidence: {actor.evidence_ids?.join(', ') || 'none'}
                    </p>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptySection message="No threat actors in this report scope." />
            )}
          </Section>

          <Section icon={ShieldAlert} title="Indicators" count={data.indicators?.length}>
            {data.indicators?.length ? (
              <ul className="space-y-2.5">
                {data.indicators.map((indicator) => (
                  <li key={indicator.id} className="rounded-md border border-slate-700/40 bg-navy-800/40 p-3 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-slate-100">
                        #{indicator.id} {indicator.indicator_type}: <span className="font-mono text-cyan-300">{indicator.value}</span>
                      </span>
                      <span className="text-cyan-300">{indicator.confidence_level}</span>
                    </div>
                    {indicator.description && <p className="mt-1 text-slate-400">{indicator.description}</p>}
                    <p className="mt-1.5 font-mono text-[11px] text-slate-500">
                      {indicator.node_id} • first seen: {indicator.first_seen || '—'} • last seen: {indicator.last_seen || '—'} •
                      evidence: {indicator.evidence_ids?.join(', ') || 'none'}
                    </p>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptySection message="No indicators in this report scope." />
            )}
          </Section>

          <Section icon={Activity} title="Activities" count={data.activities?.length}>
            {data.activities?.length ? (
              <ul className="space-y-2.5">
                {data.activities.map((activity) => (
                  <li key={activity.id} className="rounded-md border border-slate-700/40 bg-navy-800/40 p-3 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-slate-100">#{activity.id} {activity.title}</span>
                      <span className="font-mono text-cyan-300">{activity.event_date || '—'}</span>
                    </div>
                    {activity.description && <p className="mt-1 text-slate-400">{activity.description}</p>}
                    <p className="mt-1.5 font-mono text-[11px] text-slate-500">
                      {activity.activity_type} • actors: {activity.actor_ids?.join(', ') || 'none'} •
                      indicators: {activity.indicator_ids?.join(', ') || 'none'} •
                      evidence: {activity.evidence_ids?.join(', ') || 'none'}
                    </p>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptySection message="No activities in this report scope." />
            )}
          </Section>

          <Section icon={FileText} title="Evidence References" count={data.evidence?.length}>
            {data.evidence?.length ? (
              <ul className="space-y-2.5">
                {data.evidence.map((item) => (
                  <li key={item.id} className="rounded-md border border-slate-700/40 bg-navy-800/40 p-3 text-xs">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-slate-100">#{item.id} {item.title}</span>
                      <span className="rounded bg-violet-500/10 px-1.5 py-0.5 text-[10px] text-violet-300 ring-1 ring-violet-400/20">
                        {item.simulated ? 'simulated / fictional' : item.data_classification}
                      </span>
                    </div>
                    <p className="mt-1 text-slate-400">
                      {item.source_name || 'Unspecified source'} • collected: {formatDate(item.collected_at)}
                    </p>
                    {item.description && <p className="mt-1 text-slate-500">{item.description}</p>}
                    <p className="mt-1.5 font-mono text-[11px] text-slate-500">
                      {item.node_id} • cited by relationships: {item.referenced_by_relationships?.join(', ') || 'none'}
                    </p>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptySection message="No simulated evidence references in this report scope." />
            )}
          </Section>

          <Section icon={Link2} title="Existing Relationships" count={data.relationships?.length}>
            {data.relationships?.length ? (
              <ul className="space-y-2.5">
                {data.relationships.map((rel) => (
                  <li key={rel.id} className="rounded-md border border-slate-700/40 bg-navy-800/40 p-3 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-mono text-cyan-300">
                        {rel.source} → {rel.target}
                      </span>
                      <span className="text-slate-300">{rel.relationship_type} ({rel.confidence_level})</span>
                    </div>
                    {rel.description && <p className="mt-1 text-slate-400">{rel.description}</p>}
                    <p className="mt-1 text-slate-500">
                      Evidence: {rel.evidence ? `#${rel.evidence.id} ${rel.evidence.title} (${rel.evidence.data_classification})` : 'none'}
                    </p>
                    <p className="mt-1 flex items-center gap-1 text-[11px] text-amber-200/80">
                      <AlertTriangle size={11} /> {rel.association_notice}
                    </p>
                  </li>
                ))}
              </ul>
            ) : (
              <EmptySection message="No stored relationships in this report scope." />
            )}
          </Section>

          <Section icon={ShieldAlert} title="Similarity Findings" count={similarity?.results?.length ?? 0}>
            {similarity ? (
              <div className="space-y-3">
                <div className="rounded-md border border-amber-400/25 bg-amber-400/5 p-2.5 text-[11px] text-amber-200/90">
                  <strong>{similarity.classification || 'possible_association'}</strong> —{' '}
                  {similarity.association_notice || 'Possible association requiring analyst review; not identity proof.'}
                </div>
                {similarity.query && (
                  <p className="text-xs text-slate-400">
                    Query record: <span className="font-mono text-cyan-300">{similarity.query.entity_type}:{similarity.query.id}</span>{' '}
                    {similarity.query.label}
                  </p>
                )}
                {similarity.results?.length ? (
                  <ul className="space-y-2">
                    {similarity.results.map((item, index) => (
                      <li key={`${item.entity_type}-${item.id}-${index}`} className="rounded-md border border-slate-700/40 bg-navy-800/40 p-2.5 text-xs">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-medium text-slate-200">
                            {item.entity_type}:{item.id} — {item.label}
                          </span>
                          <span className="font-mono text-cyan-300">score {item.similarity_score}</span>
                        </div>
                        {item.matching_terms?.length > 0 && (
                          <p className="mt-1 text-[11px] text-slate-500">
                            Shared terms: {item.matching_terms.join(', ')}
                          </p>
                        )}
                        <p className="mt-1 text-[11px] text-amber-200/80">{item.note}</p>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <EmptySection message="No similarity candidates above the configured threshold." />
                )}
                <p className="text-[11px] text-slate-500">{similarity.disclaimer}</p>
              </div>
            ) : (
              <EmptySection message="Similarity analysis was not included in this report." />
            )}
          </Section>
        </div>

        {(graph || timeline) && (
          <div className="rounded-lg border border-slate-700/40 bg-navy-900/30 p-3 text-xs text-slate-400">
            <span className="font-semibold text-slate-300">Included snapshots: </span>
            {graph && (
              <span>
                Graph ({graph.meta?.node_count ?? 0} nodes, {graph.meta?.edge_count ?? 0} edges) — {graph.disclaimer}{' '}
              </span>
            )}
            {timeline && (
              <span>
                Timeline ({timeline.count ?? timeline.results?.length ?? 0} events) — {timeline.disclaimer}
              </span>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
