import { useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Copy,
  Database,
  FlaskConical,
  Info,
  Loader2,
  Play,
  Rss,
  ShieldAlert,
} from 'lucide-react';
import StatCard from '../components/common/StatCard';
import { useAuth } from '../context/AuthContext';
import { listFeedSources, previewFeedFixture } from '../services/api';

const DEFAULT_SOURCE_SLUG = 'threatfox';
const DEFAULT_THREATFOX_FIXTURE = 'threatfox_test_fixture';

const SOURCE_FIXTURE_OPTIONS = {
  threatfox: [
    {
      value: 'threatfox_test_fixture',
      label: 'threatfox_test_fixture — valid set (5 unique IOCs + 1 duplicate)',
      description:
        'Fictional valid IOC set covering domain, ip:port, url, md5_hash, sha256_hash, plus one duplicate domain entry.',
    },
    {
      value: 'threatfox_expired_fixture',
      label: 'threatfox_expired_fixture — expiry states (2 expired + 1 active)',
      description: 'Fictional IOCs demonstrating 180-day expiry derivation and active/expired status.',
    },
    {
      value: 'threatfox_invalid_records_fixture',
      label: 'threatfox_invalid_records_fixture — validation errors (16 invalid + 1 survivor)',
      description:
        'Fictional document with 14 field/type validation failures, 2 unsupported IOC types (mutex, sha1_hash), and 1 valid survivor.',
    },
    {
      value: 'threatfox_malformed_fixture',
      label: 'threatfox_malformed_fixture — malformed document (expected HTTP 400)',
      description:
        'Intentionally malformed fictional fixture rejected at document validation (HTTP 400, valid=false).',
    },
  ],
  'cisa-kev': [
    { value: 'cisa_kev_test_fixture', label: 'cisa_kev_test_fixture — local test fixture' },
    { value: 'cisa_kev_invalid_records_fixture', label: 'cisa_kev_invalid_records_fixture — invalid records' },
    { value: 'cisa_kev_malformed_fixture', label: 'cisa_kev_malformed_fixture — malformed document' },
  ],
  urlhaus: [
    { value: 'urlhaus_test_fixture', label: 'urlhaus_test_fixture — local test fixture' },
    { value: 'urlhaus_invalid_records_fixture', label: 'urlhaus_invalid_records_fixture — invalid records' },
    { value: 'urlhaus_malformed_fixture', label: 'urlhaus_malformed_fixture — malformed document' },
  ],
};

const CLASSIFICATION_ROWS = [
  { key: 'valid_active', label: 'Valid active', hint: 'Valid, unique, not expired (kept in preview)' },
  { key: 'valid_expired', label: 'Valid expired', hint: 'Valid, unique, past expiry (historical)' },
  { key: 'invalid', label: 'Invalid (other validation)', hint: 'Rejected by field/value validation' },
  { key: 'unsupported', label: 'Unsupported IOC type', hint: 'Rejected ioc_type (also counted in invalid_records)' },
  { key: 'duplicate', label: 'Duplicate', hint: 'Normalized IOC already seen (first kept)' },
  { key: 'not_evaluated_limit', label: 'Not evaluated (limit)', hint: 'Skipped beyond max_records bound' },
];

const inputClass =
  'w-full rounded-lg border border-slate-700/70 bg-navy-900/80 px-3 py-2 text-sm text-slate-100 outline-none placeholder:text-slate-500 focus:border-cyan-400/60';

function extractPreviewBody(err) {
  const data = err?.response?.data;
  if (
    data &&
    typeof data === 'object' &&
    !Array.isArray(data) &&
    (data.summary || Array.isArray(data.records) || typeof data.valid === 'boolean')
  ) {
    return data;
  }
  return null;
}

function formatRequestError(err) {
  const status = err?.response?.status;
  if (!status) {
    return 'Unable to reach the local feed API. No external feed was contacted.';
  }
  if (status === 401 || status === 403) {
    return `Permission denied (HTTP ${status}). Feed preview requires an authenticated staff account.`;
  }
  const data = err?.response?.data;
  if (data && typeof data === 'object') {
    if (typeof data.detail === 'string') return data.detail;
    const parts = Object.entries(data).map(([key, value]) => {
      const text = Array.isArray(value) ? value.join(' ') : String(value);
      return `${key}: ${text}`;
    });
    if (parts.length) return parts.join(' · ');
  }
  return `Preview request failed (HTTP ${status}).`;
}

function formatDateTime(value) {
  if (!value) return '—';
  return String(value).replace('T', ' ').replace('+00:00', ' UTC');
}

function SourcePill({ children, tone = 'slate' }) {
  const tones = {
    slate: 'bg-slate-700/40 text-slate-200 ring-slate-600/50',
    cyan: 'bg-cyan-500/15 text-cyan-200 ring-cyan-400/30',
    emerald: 'bg-emerald-500/15 text-emerald-200 ring-emerald-400/30',
    amber: 'bg-amber-500/15 text-amber-200 ring-amber-400/30',
    rose: 'bg-rose-500/15 text-rose-200 ring-rose-400/30',
  };
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-medium ring-1 ${tones[tone] || tones.slate}`}>
      {children}
    </span>
  );
}

export default function FeedManagement() {
  const { isStaff } = useAuth();
  const [sources, setSources] = useState([]);
  const [sourcesLoading, setSourcesLoading] = useState(false);
  const [sourcesError, setSourcesError] = useState(null);
  const [selectedSlug, setSelectedSlug] = useState(DEFAULT_SOURCE_SLUG);
  const [selectedFixture, setSelectedFixture] = useState(DEFAULT_THREATFOX_FIXTURE);
  const [maxRecordsInput, setMaxRecordsInput] = useState('');
  const [previewing, setPreviewing] = useState(false);
  const [preview, setPreview] = useState(null);
  const [previewHttpStatus, setPreviewHttpStatus] = useState(null);
  const [requestError, setRequestError] = useState(null);

  useEffect(() => {
    if (!isStaff) return undefined;
    let cancelled = false;
    setSourcesLoading(true);
    setSourcesError(null);
    listFeedSources({ page_size: 100 })
      .then((response) => {
        if (cancelled) return;
        const data = response.data;
        const rows = Array.isArray(data) ? data : data?.results || [];
        setSources(rows);
      })
      .catch((err) => {
        if (cancelled) return;
        setSourcesError(err?.response?.status ? `HTTP ${err.response.status}` : 'network unavailable');
      })
      .finally(() => {
        if (!cancelled) setSourcesLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [isStaff]);

  const sourceOptions = useMemo(() => {
    const bySlug = new Map(sources.map((source) => [source.slug, source]));
    if (!bySlug.has(DEFAULT_SOURCE_SLUG)) {
      bySlug.set(DEFAULT_SOURCE_SLUG, { slug: DEFAULT_SOURCE_SLUG, name: 'ThreatFox', enabled: false });
    }
    return Array.from(bySlug.values()).sort((a, b) => {
      if (a.slug === DEFAULT_SOURCE_SLUG) return -1;
      if (b.slug === DEFAULT_SOURCE_SLUG) return 1;
      return String(a.name || a.slug).localeCompare(String(b.name || b.slug));
    });
  }, [sources]);

  const selectedSource = sourceOptions.find((source) => source.slug === selectedSlug) || null;
  const fixtureOptions = SOURCE_FIXTURE_OPTIONS[selectedSlug] || [];
  const selectedFixtureMeta =
    fixtureOptions.find((option) => option.value === selectedFixture) || null;

  const handleSourceChange = (event) => {
    const nextSlug = event.target.value;
    setSelectedSlug(nextSlug);
    const options = SOURCE_FIXTURE_OPTIONS[nextSlug] || [];
    setSelectedFixture(options[0]?.value || '');
    setPreview(null);
    setPreviewHttpStatus(null);
    setRequestError(null);
  };

  const handlePreview = async () => {
    if (!isStaff || previewing) return;
    setRequestError(null);
    setPreview(null);
    setPreviewHttpStatus(null);

    const payload = { mode: 'fixture', fixture: selectedFixture };
    if (maxRecordsInput.trim() !== '') {
      const parsed = Number(maxRecordsInput);
      if (!Number.isInteger(parsed) || parsed < 1 || parsed > 5000) {
        setRequestError('max_records must be a whole number between 1 and 5000.');
        return;
      }
      payload.max_records = parsed;
    }

    setPreviewing(true);
    try {
      const response = await previewFeedFixture(selectedSlug, payload);
      setPreview(response.data);
      setPreviewHttpStatus(response.status || 200);
    } catch (err) {
      const previewBody = extractPreviewBody(err);
      setPreviewHttpStatus(err?.response?.status || null);
      if (previewBody) {
        setPreview(previewBody);
      } else {
        setRequestError(formatRequestError(err));
      }
    } finally {
      setPreviewing(false);
    }
  };

  if (!isStaff) {
    return (
      <div className="glass-card flex flex-col items-center justify-center gap-3 py-16 text-center">
        <ShieldAlert size={28} className="text-amber-300" />
        <p className="text-base font-semibold text-slate-100">Staff access required</p>
        <p className="max-w-md text-sm text-slate-400">
          Feed management and fixture preview are restricted to authenticated staff users.
        </p>
      </div>
    );
  }

  const summary = preview?.summary || {};
  const classification = preview?.classification || {};
  const warnings = Array.isArray(preview?.warnings) ? preview.warnings : [];
  const errors = Array.isArray(preview?.errors) ? preview.errors : [];
  const notices = Array.isArray(preview?.notices) ? preview.notices : [];
  const records = Array.isArray(preview?.records) ? preview.records : [];
  const duplicates = Array.isArray(preview?.duplicates) ? preview.duplicates : [];
  const invalidDetails = Array.isArray(preview?.invalid_details) ? preview.invalid_details : [];

  return (
    <div className="space-y-6">
      <div
        className="flex items-start gap-3 rounded-xl border border-cyan-400/30 bg-cyan-500/10 px-4 py-3 text-sm text-cyan-100"
        role="note"
        aria-label="Fixture-only safety notice"
      >
        <FlaskConical size={18} className="mt-0.5 shrink-0 text-cyan-300" />
        <div>
          <p className="font-semibold">Fixture-only preview — no live fetch, no ingestion, no writes</p>
          <p className="mt-0.5 text-xs text-cyan-100/80">
            Preview parses local fictional TEST FIXTURE documents in memory only. It never contacts external feeds, never creates{' '}
            <code className="font-mono">FeedSyncRun</code> or notifications, never modifies actors, evidence, relationships, or risk scores,
            and never enables a feed source. Confidence scores are source-reported and never proof of maliciousness or attribution.
          </p>
        </div>
      </div>

      <section className="glass-card p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Rss size={16} className="text-cyan-300" />
            <h2 className="section-title">Feed Management — Fixture Preview</h2>
          </div>
          <SourcePill tone="cyan">Staff only · Fixture mode</SourcePill>
        </div>

        {sourcesError && (
          <div className="mt-4 flex items-start gap-2 rounded-lg border border-amber-400/30 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-200">
            <AlertTriangle size={14} className="mt-0.5 shrink-0" />
            <span>
              Could not load feed source definitions ({sourcesError}). ThreatFox fixture preview remains available locally.
            </span>
          </div>
        )}

        <div className="mt-5 grid gap-4 lg:grid-cols-3">
          <div>
            <label htmlFor="feed-source-select" className="mb-1.5 block text-xs font-medium text-slate-300">
              Feed source
            </label>
            <select
              id="feed-source-select"
              className={inputClass}
              value={selectedSlug}
              onChange={handleSourceChange}
              disabled={previewing}
            >
              {sourceOptions.map((source) => (
                <option key={source.slug} value={source.slug}>
                  {source.name || source.slug} ({source.slug}){source.enabled ? '' : ' — disabled'}
                </option>
              ))}
            </select>
            <p className="mt-1.5 text-xs text-slate-400">
              Source name: <span className="text-slate-200">{selectedSource?.name || selectedSlug}</span> · Identifier:{' '}
              <code className="font-mono text-cyan-300">{selectedSlug}</code> · Enabled:{' '}
              <span className="text-slate-200">{String(Boolean(selectedSource?.enabled))}</span> (unchanged by preview)
            </p>
            {sourcesLoading && <p className="mt-1 text-xs text-slate-500">Loading feed source definitions...</p>}
          </div>

          <div>
            <label htmlFor="feed-fixture-select" className="mb-1.5 block text-xs font-medium text-slate-300">
              Fictional fixture
            </label>
            <select
              id="feed-fixture-select"
              className={inputClass}
              value={selectedFixture}
              onChange={(event) => setSelectedFixture(event.target.value)}
              disabled={previewing || !fixtureOptions.length}
            >
              {fixtureOptions.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
              {!fixtureOptions.length && <option value="">No fixture preview supported for this source</option>}
            </select>
            <p className="mt-1.5 text-xs text-slate-400">
              {selectedFixtureMeta?.description ||
                'Only whitelisted fictional fixtures belonging to the selected source can be previewed. Fixture choices never cross sources.'}
            </p>
          </div>

          <div>
            <label htmlFor="feed-max-records-input" className="mb-1.5 block text-xs font-medium text-slate-300">
              Max records bound <span className="text-slate-500">(optional, 1–5000)</span>
            </label>
            <input
              id="feed-max-records-input"
              type="number"
              min={1}
              max={5000}
              step={1}
              className={inputClass}
              value={maxRecordsInput}
              onChange={(event) => setMaxRecordsInput(event.target.value)}
              placeholder="Default (500)"
              disabled={previewing}
            />
            <p className="mt-1.5 text-xs text-slate-400">
              Bounded previews report unevaluated tail entries separately as{' '}
              <code className="font-mono text-slate-300">limit_skipped_records</code>.
            </p>
          </div>
        </div>

        <div className="mt-5 flex flex-wrap items-center gap-4 border-t border-slate-700/50 pt-4">
          <button
            type="button"
            onClick={handlePreview}
            disabled={previewing || !fixtureOptions.length || !selectedFixture}
            className="inline-flex items-center gap-2 rounded-lg bg-cyan-500/20 px-4 py-2 text-sm font-semibold text-cyan-200 ring-1 ring-cyan-400/40 transition-colors hover:bg-cyan-500/30 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {previewing ? <Loader2 size={16} className="animate-spin" /> : <Play size={16} />}
            {previewing ? 'Previewing fixture...' : 'Preview Fixture'}
          </button>
          {previewing && (
            <span className="flex items-center gap-2 text-xs text-cyan-200" role="status">
              <Loader2 size={12} className="animate-spin" /> Preview in progress — parsing local fixture only...
            </span>
          )}
          <p className="text-xs text-slate-500">
            Fixture-only mode. Live fetching is not offered here and remains server-blocked for ThreatFox.
          </p>
        </div>
      </section>

      {requestError && (
        <section
          className="flex items-start gap-3 rounded-xl border border-rose-400/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-200"
          role="alert"
        >
          <AlertTriangle size={18} className="mt-0.5 shrink-0" />
          <div>
            <p className="font-semibold">Preview request failed{previewHttpStatus ? ` (HTTP ${previewHttpStatus})` : ''}</p>
            <p className="mt-1 text-xs text-rose-100/90">{requestError}</p>
            <p className="mt-1 text-xs text-rose-100/70">No records were ingested and no database rows were changed.</p>
          </div>
        </section>
      )}

      {!preview && !requestError && !previewing && (
        <section className="glass-card p-5 text-sm text-slate-400">
          <p className="font-medium text-slate-200">No preview loaded yet</p>
          <p className="mt-1 text-xs">
            ThreatFox is selected by default. Choose <code className="font-mono text-slate-300">Preview Fixture</code> to inspect normalized IOC
            metadata, classification counts, confidence values, timestamps, expiry, provenance references, warnings, and validation errors.
          </p>
        </section>
      )}

      {preview && (
        <div className="space-y-6" data-testid="preview-results" aria-busy={previewing}>
          <section className="glass-card p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="section-title">Preview Response</h3>
              <div className="flex flex-wrap items-center gap-2">
                <SourcePill tone={preview.valid ? 'emerald' : 'rose'}>
                  {preview.valid ? 'Valid document' : 'Invalid document'}
                </SourcePill>
                {previewHttpStatus != null && (
                  <SourcePill tone={previewHttpStatus === 200 ? 'cyan' : 'amber'}>HTTP {previewHttpStatus}</SourcePill>
                )}
                <SourcePill tone="slate">Mode: {preview.mode || '—'}</SourcePill>
                <SourcePill tone="cyan">Fixture only</SourcePill>
              </div>
            </div>

            <dl className="mt-4 grid gap-3 text-xs sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-lg border border-slate-700/40 bg-navy-900/40 p-3">
                <dt className="text-slate-400">Source name / identifier</dt>
                <dd className="mt-1 font-medium text-slate-100">
                  {preview.source_name || selectedSource?.name || '—'}{' '}
                  <code className="font-mono text-cyan-300">({preview.source_identifier || preview.source || selectedSlug})</code>
                </dd>
              </div>
              <div className="rounded-lg border border-slate-700/40 bg-navy-900/40 p-3">
                <dt className="text-slate-400">Fixture identification &amp; mode</dt>
                <dd className="mt-1 font-mono text-slate-100">{preview.fixture || 'none'} · {preview.mode || '—'}</dd>
              </div>
              <div className="rounded-lg border border-slate-700/40 bg-navy-900/40 p-3">
                <dt className="text-slate-400">Query status</dt>
                <dd className="mt-1">
                  <SourcePill tone={preview.query_status === 'ok' || preview.query_status === 'no_results' ? 'emerald' : 'amber'}>
                    {preview.query_status || 'not executed / rejected'}
                  </SourcePill>
                </dd>
              </div>
              <div className="rounded-lg border border-slate-700/40 bg-navy-900/40 p-3">
                <dt className="text-slate-400">Source enabled / external API</dt>
                <dd className="mt-1 text-slate-100">
                  enabled={String(Boolean(preview.source_enabled))} · API called={String(!preview.no_external_api_called)}
                </dd>
              </div>
            </dl>

            {preview.fixture_title && (
              <p className="mt-3 text-xs text-slate-400">
                Fixture title: <span className="text-slate-200">{preview.fixture_title}</span>
              </p>
            )}

            {previewHttpStatus === 400 && (
              <div className="mt-4 flex items-start gap-2 rounded-lg border border-amber-400/30 bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
                <AlertTriangle size={14} className="mt-0.5 shrink-0" />
                <span>
                  This preview returned HTTP 400. The response body below contains the structured validation errors and zero-write summary; nothing was ingested.
                </span>
              </div>
            )}

            <div className="mt-3 flex items-start gap-2 text-xs text-slate-400">
              <Info size={14} className="mt-0.5 shrink-0 text-cyan-300" />
              <span>{preview.confidence_note || 'Confidence values (0-100) are source-reported and are not proof of maliciousness or attribution.'}</span>
            </div>
          </section>

          <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              title="Total records fetched"
              value={summary.records_fetched ?? preview.total_source_records ?? 0}
              change={`Source document entries (declared: ${preview.declared_count ?? '—'})`}
              icon={Database}
              tone="cyan"
            />
            <StatCard
              title="Valid records"
              value={summary.valid_records ?? records.length}
              change={`${summary.active_records ?? 0} active · ${summary.expired_records ?? 0} expired`}
              icon={CheckCircle2}
              tone="cyan"
            />
            <StatCard
              title="Invalid records"
              value={summary.invalid_records ?? errors.length}
              change={`${summary.unsupported_records ?? 0} unsupported · ${summary.other_invalid_records ?? 0} other invalid`}
              icon={ShieldAlert}
              tone="rose"
            />
            <StatCard
              title="Duplicate records"
              value={summary.duplicate_records ?? duplicates.length}
              change={`${summary.limit_skipped_records ?? 0} skipped by max_records bound`}
              icon={Copy}
              tone="blue"
            />
          </section>

          <div className="grid gap-6 lg:grid-cols-2">
            <section className="glass-card p-5">
              <h3 className="section-title">Classification Partition</h3>
              <p className="mt-1 text-xs text-slate-400">
                Mutually exclusive buckets over all source document entries — every entry lands in exactly one bucket.
              </p>
              <div className="mt-4 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="text-slate-400">
                    <tr className="border-b border-slate-700/50">
                      <th className="py-2 pr-3 font-medium">Category</th>
                      <th className="py-2 pr-3 font-medium">Count</th>
                      <th className="py-2 font-medium">Meaning</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-700/30">
                    {CLASSIFICATION_ROWS.map((row) => (
                      <tr key={row.key}>
                        <td className="py-2 pr-3 text-slate-200">
                          {row.label}
                          <span className="ml-2 font-mono text-[10px] text-slate-500">{row.key}</span>
                        </td>
                        <td className="py-2 pr-3 font-semibold text-cyan-200">
                          {classification[row.key] ?? summary[`${row.key}s`] ?? 0}
                        </td>
                        <td className="py-2 text-slate-400">{row.hint}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="mt-3 text-xs text-slate-400">
                Total source records: <span className="text-slate-200">{classification.total_source_records ?? summary.total_source_records ?? 0}</span>{' '}
                · Evaluated: <span className="text-slate-200">{classification.evaluated_records ?? 0}</span> · Reconciled:{' '}
                <SourcePill tone={classification.reconciled ? 'emerald' : 'amber'}>
                  {classification.reconciled ? 'Yes' : 'Check'}
                </SourcePill>
              </p>
            </section>

            <section className="glass-card p-5">
              <h3 className="section-title">Validation Warnings ({warnings.length})</h3>
              <p className="mt-1 text-xs text-slate-400">
                Count-based operational warnings — separate from per-record validation errors and parser notices.
              </p>
              {warnings.length ? (
                <ul className="mt-4 space-y-2" aria-label="Preview warnings">
                  {warnings.map((warning, index) => (
                    <li
                      key={`${index}-${warning.slice(0, 24)}`}
                      className="flex items-start gap-2 rounded-lg border border-amber-400/25 bg-amber-500/10 px-3 py-2 text-xs text-amber-100"
                    >
                      <AlertTriangle size={14} className="mt-0.5 shrink-0 text-amber-300" />
                      <span>{warning}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-4 text-xs text-slate-500">No warnings for this preview.</p>
              )}
            </section>
          </div>

          <section className="glass-card p-5">
            <h3 className="section-title">Validation Errors ({errors.length})</h3>
            <p className="mt-1 text-xs text-slate-400">
              Static, sanitized per-record messages (never echoing raw invalid IOC values or secrets). Unsupported{' '}
              <code className="font-mono">ioc_type</code> entries remain included in{' '}
              <code className="font-mono">invalid_records</code> and broken out in <code className="font-mono">unsupported_records</code>.
            </p>
            {invalidDetails.length ? (
              <div className="mt-4 max-h-72 overflow-auto rounded-lg border border-slate-700/50">
                <table className="w-full text-left text-xs">
                  <thead className="sticky top-0 bg-navy-800 text-slate-300">
                    <tr>
                      <th className="px-3 py-2 font-medium">Record index</th>
                      <th className="px-3 py-2 font-medium">Category</th>
                      <th className="px-3 py-2 font-medium">Error message</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-700/30">
                    {invalidDetails.map((item, index) => (
                      <tr key={`${item.record_index ?? index}-${index}`}>
                        <td className="px-3 py-2 font-mono text-slate-200">{item.record_index ?? '—'}</td>
                        <td className="px-3 py-2">
                          {item.category === 'unsupported_ioc_type' ? (
                            <SourcePill tone="amber">Unsupported IOC type</SourcePill>
                          ) : (
                            <SourcePill tone="rose">Validation error</SourcePill>
                          )}
                        </td>
                        <td className="px-3 py-2 font-mono text-[11px] text-slate-200">{item.message}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : errors.length ? (
              <ul className="mt-4 max-h-64 space-y-1.5 overflow-auto" aria-label="Validation errors">
                {errors.map((message, index) => (
                  <li key={`${index}-${message.slice(0, 20)}`} className="rounded bg-navy-900/60 px-3 py-1.5 font-mono text-xs text-rose-200">
                    {message}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-3 text-xs text-emerald-300">No per-record validation errors.</p>
            )}
          </section>

          {duplicates.length > 0 && (
            <section className="glass-card p-5">
              <h3 className="section-title">Duplicate Records ({duplicates.length})</h3>
              <p className="mt-1 text-xs text-slate-400">
                Duplicates are skipped in normalized results (first valid occurrence kept) and itemized here with their own upstream IDs,
                confidence, and timestamps. Invalid entries with a matching IOC are never counted as duplicates.
              </p>
              <div className="mt-4 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="text-slate-400">
                    <tr className="border-b border-slate-700/50">
                      <th className="py-2 pr-3 font-medium">Record #</th>
                      <th className="py-2 pr-3 font-medium">Normalized IOC</th>
                      <th className="py-2 pr-3 font-medium">ThreatFox ID</th>
                      <th className="py-2 pr-3 font-medium">Confidence</th>
                      <th className="py-2 pr-3 font-medium">Expires at</th>
                      <th className="py-2 font-medium">Provenance reference</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-700/30">
                    {duplicates.map((dup) => (
                      <tr key={`dup-${dup.record_index}-${dup.threatfox_id || dup.external_id}`}>
                        <td className="py-2 pr-3 font-mono text-slate-300">{dup.record_index}</td>
                        <td className="py-2 pr-3 font-mono text-cyan-200">{dup.external_id}</td>
                        <td className="py-2 pr-3 font-mono text-slate-200">{dup.threatfox_id || dup.raw_metadata?.threatfox_id || '—'}</td>
                        <td className="py-2 pr-3 text-slate-200">{dup.confidence_level ?? '—'}</td>
                        <td className="py-2 pr-3 text-slate-300">{formatDateTime(dup.expires_at)}</td>
                        <td className="py-2 font-mono text-[11px] text-slate-400">{dup.provenance_url || '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}

          <section className="glass-card p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="section-title">Normalized IOC Records ({records.length})</h3>
              <SourcePill tone="slate">Inert strings · never resolved or visited</SourcePill>
            </div>
            {records.length ? (
              <div className="mt-4 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="text-slate-400">
                    <tr className="border-b border-slate-700/50">
                      <th className="py-2 pr-3 font-medium">Normalized IOC / Type</th>
                      <th className="py-2 pr-3 font-medium">Confidence</th>
                      <th className="py-2 pr-3 font-medium">Expiry status</th>
                      <th className="py-2 pr-3 font-medium">First seen</th>
                      <th className="py-2 pr-3 font-medium">Last seen</th>
                      <th className="py-2 pr-3 font-medium">Provenance &amp; IDs</th>
                      <th className="py-2 font-medium">Allowlisted metadata</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-700/30 align-top">
                    {records.map((record, index) => (
                      <tr key={`${record.external_id || record.cve_id || index}-${record.threatfox_id || index}`}>
                        <td className="py-2.5 pr-3">
                          <code className="font-mono text-cyan-200">{record.external_id || record.cve_id}</code>
                          <div className="mt-0.5 text-[11px] text-slate-400">
                            {record.ioc_type || record.external_type || '—'} · {record.data_classification || '—'}
                          </div>
                          {record.family && <div className="mt-0.5 text-[11px] text-slate-300">Label: {record.family}</div>}
                        </td>
                        <td className="py-2.5 pr-3">
                          <span className="font-semibold text-slate-100">{record.confidence_level ?? '—'}</span>
                          {record.confidence_level != null && <span className="text-slate-500">/100</span>}
                        </td>
                        <td className="py-2.5 pr-3">
                          {record.expiry_status || record.expired != null ? (
                            <SourcePill tone={(record.expiry_status ? record.expiry_status === 'expired' : record.expired) ? 'amber' : 'emerald'}>
                              {(record.expiry_status ? record.expiry_status === 'expired' : record.expired) ? 'Expired' : 'Active'}
                            </SourcePill>
                          ) : (
                            '—'
                          )}
                          <div className="mt-1 text-[11px] text-slate-400">{formatDateTime(record.expires_at)}</div>
                        </td>
                        <td className="py-2.5 pr-3 text-slate-300">{formatDateTime(record.first_seen || record.source_first_seen)}</td>
                        <td className="py-2.5 pr-3 text-slate-300">{formatDateTime(record.last_seen || record.source_last_seen)}</td>
                        <td className="py-2.5 pr-3">
                          <code className="break-all font-mono text-[11px] text-slate-300">{record.provenance_url || '—'}</code>
                          <div className="mt-0.5 text-[11px] text-slate-500">
                            ThreatFox ID: {record.threatfox_id || record.raw_metadata?.threatfox_id || '—'}
                          </div>
                        </td>
                        <td className="py-2.5">
                          <details className="text-xs text-cyan-300">
                            <summary className="cursor-pointer select-none">Metadata</summary>
                            <pre className="mt-2 max-w-xs overflow-x-auto rounded bg-navy-900/90 p-2 text-[10px] text-slate-300">
                              {JSON.stringify(record.raw_metadata || {}, null, 2)}
                            </pre>
                          </details>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="mt-3 text-xs text-slate-400">No valid unique IOC records were returned for this document.</p>
            )}

            {notices.length > 0 && (
              <details className="mt-4 rounded-lg border border-slate-700/50 bg-navy-900/40 px-3 py-2 text-xs text-slate-300">
                <summary className="cursor-pointer select-none text-slate-200">Parser notices ({notices.length})</summary>
                <ul className="mt-2 space-y-1 font-mono text-[11px] text-slate-400">
                  {notices.map((notice, index) => (
                    <li key={`${index}-${notice.slice(0, 20)}`}>{notice}</li>
                  ))}
                </ul>
              </details>
            )}

            {preview.disclaimer && (
              <p className="mt-4 border-t border-slate-700/50 pt-3 text-xs leading-relaxed text-slate-400">{preview.disclaimer}</p>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
