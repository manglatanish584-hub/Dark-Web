import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import ProtectedRoute from '../components/auth/ProtectedRoute';
import { useAuth } from '../context/AuthContext';
import { ingestFeedFixture, listFeedSources, previewFeedFixture } from '../services/api';
import FeedManagement from './FeedManagement';

vi.mock('../context/AuthContext', () => ({
  useAuth: vi.fn(),
}));

vi.mock('../services/api', () => ({
  ingestFeedFixture: vi.fn(),
  listFeedSources: vi.fn(),
  previewFeedFixture: vi.fn(),
}));

const STAFF_SOURCES = [
  { id: 1, name: 'CISA KEV', slug: 'cisa-kev', enabled: false },
  { id: 2, name: 'URLhaus', slug: 'urlhaus', enabled: false },
  { id: 3, name: 'ThreatFox', slug: 'threatfox', enabled: false },
  { id: 4, name: 'AlienVault OTX', slug: 'alienvault-otx', enabled: false },
];

function makeRecord(overrides = {}) {
  return {
    external_id: 'domain-alpha.example.com',
    external_type: 'domain',
    indicator_value: 'domain-alpha.example.com',
    ioc_type: 'domain',
    threatfox_id: '900001',
    family: 'FixtureAlphaLabel',
    threat_type: 'botnet_cc',
    tags: ['test-fixture', 'fictional'],
    source: 'threatfox',
    data_classification: 'simulated',
    provenance_url: 'https://example.invalid/threatfox-fixture/900001/',
    confidence_level: 85,
    expired: false,
    expiry_status: 'active',
    expires_at: '2027-05-30T08:15:00+00:00',
    first_seen: '2026-12-01T08:15:00+00:00',
    last_seen: '2026-12-20T12:00:00+00:00',
    source_first_seen: '2026-12-01T08:15:00+00:00',
    source_last_seen: '2026-12-20T12:00:00+00:00',
    fields: { ioc_type: 'domain', confidence_level: 85 },
    raw_metadata: { threatfox_id: '900001', family: 'FixtureAlphaLabel' },
    ...overrides,
  };
}

function makePreviewBody(overrides = {}) {
  return {
    source: 'threatfox',
    source_name: 'ThreatFox',
    source_identifier: 'threatfox',
    source_enabled: false,
    mode: 'fixture',
    live: false,
    fixture: 'threatfox_test_fixture',
    fixture_mode: true,
    fixture_title: '[TEST FIXTURE - NOT A REAL THREATFOX RECORD] Fictional valid IOC response',
    preview_only: true,
    fixture_only: true,
    sync_supported: false,
    attribution_performed: false,
    valid: true,
    query_status: 'ok',
    declared_count: 6,
    total_source_records: 6,
    summary: {
      records_fetched: 6,
      records_created: 0,
      records_updated: 0,
      records_skipped: 1,
      records_failed: 0,
      total_source_records: 6,
      valid_records: 5,
      invalid_records: 0,
      active_records: 5,
      expired_records: 0,
      unsupported_records: 0,
      other_invalid_records: 0,
      duplicate_records: 1,
      limit_skipped_records: 0,
    },
    classification: {
      valid_active: 5,
      valid_expired: 0,
      invalid: 0,
      unsupported: 0,
      duplicate: 1,
      not_evaluated_limit: 0,
      total_source_records: 6,
      evaluated_records: 6,
      reconciled: true,
    },
    confidence_note:
      'Confidence values (0-100) are source-reported scores preserved verbatim; they are not proof of maliciousness, compromise, or actor attribution.',
    warnings: [
      '1 duplicate record(s) skipped by normalized IOC value; the first valid occurrence was kept and duplicate occurrences remain reported in duplicates and notices.',
    ],
    errors: [],
    notices: ['Record 5: duplicate external_id domain-alpha.example.com in document.'],
    records: [
      makeRecord(),
      makeRecord({
        external_id: '192.0.2.44:8443',
        ioc_type: 'ip:port',
        threatfox_id: '900002',
        confidence_level: 70,
        provenance_url: 'https://example.invalid/threatfox-fixture/900002/',
        raw_metadata: { threatfox_id: '900002', ip_address: '192.0.2.44', port: 8443 },
      }),
    ],
    duplicates: [
      makeRecord({
        record_index: 5,
        category: 'duplicate',
        threatfox_id: '900006',
        confidence_level: 40,
        provenance_url: 'https://example.invalid/threatfox-fixture/900006/',
        raw_metadata: { threatfox_id: '900006' },
      }),
    ],
    invalid_details: [],
    to_create: [],
    to_update: [],
    unchanged: [],
    disclaimer: '[TEST FIXTURE] Fictional ThreatFox preview only. Not real threat intelligence.',
    no_external_api_called: true,
    ...overrides,
  };
}

function makeIngestionBody(overrides = {}) {
  return {
    source: 'threatfox',
    source_name: 'ThreatFox',
    source_identifier: 'threatfox',
    source_enabled: false,
    mode: 'fixture',
    live: false,
    fixture: 'threatfox_test_fixture',
    fixture_mode: true,
    fixture_only: true,
    preview_only: false,
    ingestion_performed: true,
    document_rejected: false,
    sync_supported: false,
    attribution_performed: false,
    valid: true,
    created: 5,
    updated: 0,
    skipped: 1,
    expired: 0,
    invalid: 0,
    failed: 0,
    total_source_records: 6,
    partial_failure: false,
    reconciled: true,
    duplicate_records: 1,
    limit_skipped_records: 0,
    unchanged_records: 0,
    unsupported_records: 0,
    other_invalid_records: 0,
    invalid_records: 0,
    expired_records: 0,
    new_indicators: 4,
    existing_indicators: 1,
    indicators_created: 4,
    indicators_reused: 1,
    provenance_refs_created: 5,
    provenance_refs_updated: 0,
    data_classification: 'simulated',
    confidence_mapping: { low: '0-39', medium: '40-69', high: '70-100' },
    summary: {
      created: 5,
      updated: 0,
      skipped: 1,
      expired: 0,
      invalid: 0,
      failed: 0,
      total_source_records: 6,
      reconciled: true,
      indicators_created: 4,
      indicators_reused: 1,
      unchanged_records: 0,
      duplicate_records: 1,
      limit_skipped_records: 0,
      unsupported_records: 0,
    },
    confidence_note:
      'Confidence values (0-100) are source-reported scores preserved verbatim; they are not proof of maliciousness.',
    confidence_bucket_note:
      "Exact ThreatFox confidence_level (0-100) is preserved verbatim in raw_metadata['confidence_level'].",
    warnings: [],
    errors: [],
    notices: [],
    invalid_details: [],
    failed_details: [],
    duplicates: [],
    records: [],
    disclaimer: '[TEST FIXTURE] Fictional ThreatFox fixture ingestion only. Not real threat intelligence.',
    no_external_api_called: true,
    ...overrides,
  };
}

function setAuth({ isAuthenticated = true, isStaff = true } = {}) {
  useAuth.mockReturnValue({
    user: isAuthenticated ? { id: 1, username: isStaff ? 'staff' : 'analyst', is_staff: isStaff } : null,
    loading: false,
    isAuthenticated,
    isStaff,
    sessionExpired: false,
  });
}

function renderPage(route = '/feeds') {
  return render(
    <MemoryRouter initialEntries={[route]}>
      <Routes>
        <Route path="/login" element={<div>Login page</div>} />
        <Route
          path="/feeds"
          element={
            <ProtectedRoute requireStaff>
              <FeedManagement />
            </ProtectedRoute>
          }
        />
      </Routes>
    </MemoryRouter>
  );
}

async function clickPreview() {
  fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
  await waitFor(() => expect(previewFeedFixture).toHaveBeenCalledTimes(1));
}

describe('FeedManagement fixture preview UI', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    setAuth({ isAuthenticated: true, isStaff: true });
    listFeedSources.mockResolvedValue({ data: { results: STAFF_SOURCES } });
    previewFeedFixture.mockResolvedValue({ status: 200, data: makePreviewBody() });
    ingestFeedFixture.mockResolvedValue({ status: 200, data: makeIngestionBody() });
  });

  it('redirects anonymous users to login via ProtectedRoute and never calls feed APIs', async () => {
    setAuth({ isAuthenticated: false, isStaff: false });
    renderPage();
    expect(await screen.findByText('Login page')).toBeInTheDocument();
    expect(listFeedSources).not.toHaveBeenCalled();
    expect(previewFeedFixture).not.toHaveBeenCalled();
    expect(ingestFeedFixture).not.toHaveBeenCalled();
  });

  it('blocks authenticated non-staff users and never calls feed APIs', () => {
    setAuth({ isAuthenticated: true, isStaff: false });
    renderPage();
    expect(screen.getAllByText('Staff access required').length).toBeGreaterThan(0);
    expect(screen.queryByRole('button', { name: /preview fixture/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /ingest/i })).not.toBeInTheDocument();
    expect(listFeedSources).not.toHaveBeenCalled();
    expect(previewFeedFixture).not.toHaveBeenCalled();
    expect(ingestFeedFixture).not.toHaveBeenCalled();
  });

  it('also guards the page itself when isStaff is false outside ProtectedRoute', () => {
    setAuth({ isAuthenticated: true, isStaff: false });
    render(<FeedManagement />);
    expect(screen.getByText('Staff access required')).toBeInTheDocument();
    expect(listFeedSources).not.toHaveBeenCalled();
  });

  it('renders staff controls with explicit fixture-only label, ThreatFox default, and no live/sync/enable controls', async () => {
    renderPage();
    expect(await screen.findByLabelText('Feed source')).toHaveValue('threatfox');
    expect(screen.getByLabelText('Fictional fixture')).toHaveValue('threatfox_test_fixture');
    expect(
      screen.getByText(/Fixture-only preview and confirmed ThreatFox fixture ingestion — no live fetch/i)
    ).toBeInTheDocument();
    expect(screen.getByText('Staff only · Fixture mode')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /preview fixture/i })).toBeEnabled();

    const fixtureSelect = screen.getByLabelText('Fictional fixture');
    expect(within(fixtureSelect).getAllByRole('option')).toHaveLength(4);
    expect(screen.getByLabelText(/Max records bound/)).toBeInTheDocument();

    expect(screen.queryByRole('button', { name: /live/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /fetch/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /sync/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /enable/i })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: /ingest fixture/i })).toBeEnabled();
    expect(screen.queryByLabelText(/url|auth|api key|token|header/i)).not.toBeInTheDocument();

    await waitFor(() => expect(listFeedSources).toHaveBeenCalledWith({ page_size: 100 }));
    const sourceSelect = await screen.findByLabelText('Feed source');
    expect(within(sourceSelect).getByRole('option', { name: /ThreatFox \(threatfox\) — disabled/ })).toBeInTheDocument();
  });

  it('shows loading state and renders structured default preview results', async () => {
    let resolvePreview;
    previewFeedFixture.mockReturnValue(
      new Promise((resolve) => {
        resolvePreview = resolve;
      })
    );
    renderPage();
    await clickPreview();

    expect(screen.getByRole('button', { name: /previewing fixture/i })).toBeDisabled();
    expect(screen.getByRole('status')).toHaveTextContent(/Preview in progress/);
    expect(previewFeedFixture).toHaveBeenCalledWith('threatfox', {
      mode: 'fixture',
      fixture: 'threatfox_test_fixture',
    });

    resolvePreview({ status: 200, data: makePreviewBody() });
    await waitFor(() => expect(screen.getByTestId('preview-results')).toBeInTheDocument());

    expect(screen.getByText('Valid document')).toBeInTheDocument();
    expect(screen.getByText('HTTP 200')).toBeInTheDocument();
    expect(screen.getByText('Mode: fixture')).toBeInTheDocument();
    expect(
      within(screen.getByTestId('preview-results')).getByText('(threatfox)')
    ).toBeInTheDocument();
    expect(screen.getByText('ok')).toBeInTheDocument();

    // Stat cards
    const fetchedCard = screen.getByText('Total records fetched').closest('.glass-card');
    expect(within(fetchedCard).getByText('6')).toBeInTheDocument();
    const validCard = screen.getByText('Valid records').closest('.glass-card');
    expect(within(validCard).getByText('5')).toBeInTheDocument();
    expect(within(validCard).getByText('5 active · 0 expired')).toBeInTheDocument();

    // Classification partition
    const partitionHeading = screen.getByText('Classification Partition');
    const partitionCard = partitionHeading.closest('.glass-card');
    expect(within(partitionCard).getByText('Yes')).toBeInTheDocument();

    // Warnings, duplicates, confidence note, records, provenance
    expect(screen.getByLabelText('Preview warnings')).toHaveTextContent('1 duplicate record(s) skipped');
    expect(screen.getByText(/Confidence values \(0-100\) are source-reported/)).toBeInTheDocument();
    expect(screen.getByText('Duplicate Records (1)')).toBeInTheDocument();
    expect(screen.getByText('https://example.invalid/threatfox-fixture/900006/')).toBeInTheDocument();
    expect(screen.getAllByText('domain-alpha.example.com').length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText('85')).toBeInTheDocument();
    expect(screen.getByText('https://example.invalid/threatfox-fixture/900001/')).toBeInTheDocument();
    expect(screen.getAllByText('Active').length).toBeGreaterThan(0);
  });

  it('switches fixtures, shows active/expired split, and renders validation errors with unsupported breakout', async () => {
    previewFeedFixture
      .mockResolvedValueOnce({
        status: 200,
        data: makePreviewBody({
          fixture: 'threatfox_expired_fixture',
          total_source_records: 3,
          declared_count: 3,
          summary: {
            ...makePreviewBody().summary,
            records_fetched: 3,
            total_source_records: 3,
            records_skipped: 0,
            valid_records: 3,
            active_records: 1,
            expired_records: 2,
            duplicate_records: 0,
          },
          classification: {
            valid_active: 1,
            valid_expired: 2,
            invalid: 0,
            unsupported: 0,
            duplicate: 0,
            not_evaluated_limit: 0,
            total_source_records: 3,
            evaluated_records: 3,
            reconciled: true,
          },
          warnings: ['2 valid record(s) are past their expiry timestamp; expired IOCs are historical context only, not evidence of current activity.'],
          notices: [],
          duplicates: [],
          records: [
            makeRecord({ external_id: 'expired-a.example.com', expired: true, expiry_status: 'expired', threatfox_id: '900011' }),
            makeRecord({ external_id: 'expired-b.example.net', expired: true, expiry_status: 'expired', threatfox_id: '900012' }),
            makeRecord({ external_id: 'active-c.example.org', expired: false, expiry_status: 'active', threatfox_id: '900013' }),
          ],
        }),
      })
      .mockResolvedValueOnce({
        status: 200,
        data: makePreviewBody({
          fixture: 'threatfox_invalid_records_fixture',
          total_source_records: 17,
          declared_count: 17,
          summary: {
            ...makePreviewBody().summary,
            records_fetched: 17,
            total_source_records: 17,
            records_failed: 16,
            records_skipped: 0,
            valid_records: 1,
            active_records: 1,
            invalid_records: 16,
            duplicate_records: 0,
            unsupported_records: 2,
            other_invalid_records: 14,
          },
          classification: {
            valid_active: 1,
            valid_expired: 0,
            invalid: 14,
            unsupported: 2,
            duplicate: 0,
            not_evaluated_limit: 0,
            total_source_records: 17,
            evaluated_records: 17,
            reconciled: true,
          },
          warnings: [
            '2 record(s) use an unsupported ThreatFox ioc_type (supported: ip:port, domain, url, md5_hash, sha256_hash); they are included in invalid_records and itemized in unsupported_records.',
            '14 record(s) failed field or value validation and were excluded from valid results; see errors and invalid_details for indices.',
          ],
          errors: [
            'Record 0: confidence_level must be between 0 and 100.',
            'Record 8: Unsupported ThreatFox ioc_type',
            'Record 9: Unsupported ThreatFox ioc_type',
          ],
          invalid_details: [
            { record_index: 8, category: 'unsupported_ioc_type', message: 'Record 8: Unsupported ThreatFox ioc_type' },
            { record_index: 9, category: 'unsupported_ioc_type', message: 'Record 9: Unsupported ThreatFox ioc_type' },
            { record_index: 0, category: 'validation_error', message: 'Record 0: confidence_level must be between 0 and 100.' },
          ],
          duplicates: [],
          records: [makeRecord({ external_id: 'valid-survivor.example.net', threatfox_id: '900199', confidence_level: 65 })],
        }),
      });

    renderPage();
    const fixtureSelect = screen.getByLabelText('Fictional fixture');

    fireEvent.change(fixtureSelect, { target: { value: 'threatfox_expired_fixture' } });
    await clickPreview();
    await waitFor(() => expect(screen.getByText('1 active · 2 expired')).toBeInTheDocument());
    expect(screen.getAllByText('Expired')).toHaveLength(2);
    expect(screen.getByText(/2 valid record\(s\) are past their expiry/)).toBeInTheDocument();

    // Reset mocks count expectation for second call
    fireEvent.change(fixtureSelect, { target: { value: 'threatfox_invalid_records_fixture' } });
    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
    await waitFor(() => expect(previewFeedFixture).toHaveBeenCalledTimes(2));
    await waitFor(() =>
      expect(screen.getByText('Validation Errors (3)')).toBeInTheDocument()
    );
    expect(screen.getByText('Invalid records').closest('.glass-card')).toHaveTextContent('16');
    expect(screen.getByText('Invalid records').closest('.glass-card')).toHaveTextContent('2 unsupported · 14 other invalid');
    expect(screen.getAllByText('Unsupported IOC type').length).toBeGreaterThanOrEqual(3);
    expect(screen.getByText('Record 0: confidence_level must be between 0 and 100.')).toBeInTheDocument();
    expect(screen.getByText('valid-survivor.example.net')).toBeInTheDocument();
  });

  it('displays structured HTTP 400 valid=false body when malformed fixture is rejected', async () => {
    const badBody = makePreviewBody({
      valid: false,
      fixture: 'threatfox_malformed_fixture',
      fixture_title: '',
      query_status: '',
      declared_count: null,
      total_source_records: 0,
      summary: {
        records_fetched: 0,
        records_created: 0,
        records_updated: 0,
        records_skipped: 0,
        records_failed: 1,
        total_source_records: 0,
        valid_records: 0,
        invalid_records: 1,
        active_records: 0,
        expired_records: 0,
        unsupported_records: 0,
        other_invalid_records: 1,
        duplicate_records: 0,
        limit_skipped_records: 0,
      },
      classification: {
        valid_active: 0,
        valid_expired: 0,
        invalid: 0,
        unsupported: 0,
        duplicate: 0,
        not_evaluated_limit: 0,
        total_source_records: 0,
        evaluated_records: 0,
        reconciled: true,
      },
      warnings: [],
      errors: ["data must be a list of records, got str for 'threatfox_malformed_fixture'."],
      notices: [],
      records: [],
      duplicates: [],
      invalid_details: [],
    });
    previewFeedFixture.mockRejectedValue({ response: { status: 400, data: badBody } });

    renderPage();
    fireEvent.change(screen.getByLabelText('Fictional fixture'), {
      target: { value: 'threatfox_malformed_fixture' },
    });
    await clickPreview();

    await waitFor(() => expect(screen.getByTestId('preview-results')).toBeInTheDocument());
    expect(screen.getByText('Invalid document')).toBeInTheDocument();
    expect(screen.getByText('HTTP 400')).toBeInTheDocument();
    expect(screen.getByText(/This preview returned HTTP 400/)).toBeInTheDocument();
    expect(screen.getByText(badBody.errors[0])).toBeInTheDocument();
    expect(screen.getByText('Validation Errors (1)')).toBeInTheDocument();
    expect(screen.queryByText('Valid document')).not.toBeInTheDocument();
  });

  it('displays serializer field errors and permission errors without rendering preview tables', async () => {
    previewFeedFixture.mockRejectedValueOnce({
      response: { status: 400, data: { fixture: 'Fixture does not belong to this feed source.' } },
    });
    renderPage();
    await clickPreview();

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Preview request failed (HTTP 400)');
    expect(alert).toHaveTextContent('fixture: Fixture does not belong to this feed source.');
    expect(screen.queryByTestId('preview-results')).not.toBeInTheDocument();

    previewFeedFixture.mockRejectedValueOnce({ response: { status: 403, data: { detail: 'Forbidden' } } });
    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
    await waitFor(() => expect(previewFeedFixture).toHaveBeenCalledTimes(2));
    expect(await screen.findByRole('alert')).toHaveTextContent('Permission denied (HTTP 403)');
  });

  it('sends max_records bound when valid and rejects out-of-range bounds locally without an API call', async () => {
    renderPage();
    const boundInput = screen.getByLabelText(/Max records bound/);

    fireEvent.change(boundInput, { target: { value: '2' } });
    await clickPreview();
    expect(previewFeedFixture).toHaveBeenCalledWith('threatfox', {
      mode: 'fixture',
      fixture: 'threatfox_test_fixture',
      max_records: 2,
    });

    previewFeedFixture.mockClear();
    fireEvent.change(boundInput, { target: { value: '0' } });
    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
    expect(previewFeedFixture).not.toHaveBeenCalled();
    expect(screen.getByRole('alert')).toHaveTextContent('max_records must be a whole number between 1 and 5000.');

    fireEvent.change(boundInput, { target: { value: '5001' } });
    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
    expect(previewFeedFixture).not.toHaveBeenCalled();
  });

  it('scopes fixture choices to selected source and never offers ThreatFox fixtures to other sources', async () => {
    renderPage();
    const sourceSelect = await screen.findByLabelText('Feed source');
    fireEvent.change(sourceSelect, { target: { value: 'urlhaus' } });

    const fixtureSelect = screen.getByLabelText('Fictional fixture');
    expect(fixtureSelect).toHaveValue('urlhaus_test_fixture');
    expect(within(fixtureSelect).queryByRole('option', { name: /threatfox_/ })).not.toBeInTheDocument();

    fireEvent.change(sourceSelect, { target: { value: 'threatfox' } });
    expect(screen.getByLabelText('Fictional fixture')).toHaveValue('threatfox_test_fixture');
  });
});

describe('FeedManagement ThreatFox fixture ingestion UI', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    setAuth({ isAuthenticated: true, isStaff: true });
    listFeedSources.mockResolvedValue({ data: { results: STAFF_SOURCES } });
    previewFeedFixture.mockResolvedValue({ status: 200, data: makePreviewBody() });
    ingestFeedFixture.mockResolvedValue({ status: 200, data: makeIngestionBody() });
  });

  async function confirmIngestion() {
    fireEvent.click(screen.getByRole('button', { name: /ingest fixture/i }));
    fireEvent.click(await screen.findByRole('button', { name: /confirm ingestion/i }));
  }

  it('shows Ingest Fixture only for staff ThreatFox/OTX and never for other sources or non-staff', async () => {
    renderPage();
    expect(await screen.findByRole('button', { name: /ingest fixture/i })).toBeEnabled();

    const sourceSelect = screen.getByLabelText('Feed source');
    for (const slug of ['cisa-kev', 'urlhaus']) {
      fireEvent.change(sourceSelect, { target: { value: slug } });
      expect(screen.queryByRole('button', { name: /ingest/i })).not.toBeInTheDocument();
      expect(screen.queryByRole('button', { name: /live/i })).not.toBeInTheDocument();
      expect(screen.queryByRole('button', { name: /fetch/i })).not.toBeInTheDocument();
      expect(screen.queryByRole('button', { name: /sync/i })).not.toBeInTheDocument();
      expect(screen.queryByRole('button', { name: /enable/i })).not.toBeInTheDocument();
    }

    fireEvent.change(sourceSelect, { target: { value: 'alienvault-otx' } });
    expect(screen.getByRole('button', { name: /ingest fixture/i })).toBeEnabled();
    expect(screen.queryByRole('button', { name: /live/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /fetch/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /sync/i })).not.toBeInTheDocument();

    fireEvent.change(sourceSelect, { target: { value: 'threatfox' } });
    expect(screen.getByRole('button', { name: /ingest fixture/i })).toBeEnabled();
  });

  it('never renders ingestion controls or calls ingestion API for non-staff even without ProtectedRoute', () => {
    setAuth({ isAuthenticated: true, isStaff: false });
    render(<FeedManagement />);
    expect(screen.getByText('Staff access required')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /ingest/i })).not.toBeInTheDocument();
    expect(ingestFeedFixture).not.toHaveBeenCalled();
  });

  it('opens confirmation dialog explaining local simulated writes and cancel makes zero API calls', async () => {
    renderPage();
    fireEvent.click(await screen.findByRole('button', { name: /ingest fixture/i }));

    const dialog = screen.getByLabelText('Confirm fixture ingestion');
    expect(dialog).toHaveTextContent('Indicator');
    expect(dialog).toHaveTextContent('ExternalIndicatorRef');
    expect(dialog).toHaveTextContent('simulated');
    expect(dialog).toHaveTextContent('enabled=false');
    expect(dialog).toHaveTextContent('ThreatActor');
    expect(dialog).toHaveTextContent('Evidence');
    expect(dialog).toHaveTextContent('Relationship');
    expect(dialog).toHaveTextContent('RiskAssessment');
    expect(ingestFeedFixture).not.toHaveBeenCalled();

    fireEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
    expect(screen.queryByLabelText('Confirm fixture ingestion')).not.toBeInTheDocument();
    expect(ingestFeedFixture).not.toHaveBeenCalled();
    expect(screen.queryByTestId('ingestion-results')).not.toBeInTheDocument();
  });

  it('confirming calls ingestFeedFixture once with hard fixture payload and never preview or sync', async () => {
    renderPage();
    await confirmIngestion();

    await waitFor(() => expect(ingestFeedFixture).toHaveBeenCalledTimes(1));
    expect(ingestFeedFixture).toHaveBeenCalledWith('threatfox', {
      mode: 'fixture',
      fixture: 'threatfox_test_fixture',
    });
    expect(previewFeedFixture).not.toHaveBeenCalled();
    expect(await screen.findByTestId('ingestion-results')).toBeInTheDocument();
    expect(screen.queryByLabelText('Confirm fixture ingestion')).not.toBeInTheDocument();
  });

  it('renders ingestion summary with all six counts, reconciliation, simulated note, and provenance metrics', async () => {
    ingestFeedFixture.mockResolvedValue({
      status: 200,
      data: makeIngestionBody({
        warnings: ['1 duplicate record(s) skipped by normalized IOC value.'],
        confidence_note: 'Confidence values (0-100) are source-reported and not proof of attribution.',
      }),
    });

    renderPage();
    await confirmIngestion();

    const results = await screen.findByTestId('ingestion-results');
    expect(within(results).getByText('Fixture Ingestion Result Summary')).toBeInTheDocument();
    expect(within(results).getByText('HTTP 200')).toBeInTheDocument();
    expect(within(results).getByText('Ingestion document valid')).toBeInTheDocument();
    expect(within(results).getByText('Simulated fixture data')).toBeInTheDocument();
    expect(within(results).getByTestId('ingest-count-created')).toHaveTextContent('5');
    expect(within(results).getByTestId('ingest-count-updated')).toHaveTextContent('0');
    expect(within(results).getByTestId('ingest-count-skipped')).toHaveTextContent('1');
    expect(within(results).getByTestId('ingest-count-expired')).toHaveTextContent('0');
    expect(within(results).getByTestId('ingest-count-invalid')).toHaveTextContent('0');
    expect(within(results).getByTestId('ingest-count-failed')).toHaveTextContent('0');
    expect(results).toHaveTextContent('6 · reconciled=true');
    expect(results).toHaveTextContent('4 new · 1 reused');
    expect(results).toHaveTextContent('enabled=false (unchanged) · API called=false');
    expect(within(results).getByLabelText('Ingestion warnings')).toHaveTextContent(
      '1 duplicate record(s) skipped by normalized IOC value.'
    );
  });

  it('sends max_records bound and rejects invalid bounds locally without calling ingestion API', async () => {
    renderPage();
    const boundInput = await screen.findByLabelText(/Max records bound/);

    fireEvent.change(boundInput, { target: { value: '2' } });
    await confirmIngestion();
    await waitFor(() => expect(ingestFeedFixture).toHaveBeenCalledTimes(1));
    expect(ingestFeedFixture).toHaveBeenCalledWith('threatfox', {
      mode: 'fixture',
      fixture: 'threatfox_test_fixture',
      max_records: 2,
    });

    for (const bad of ['0', '5001', '-3']) {
      ingestFeedFixture.mockClear();
      fireEvent.change(boundInput, { target: { value: bad } });
      await confirmIngestion();
      expect(ingestFeedFixture).not.toHaveBeenCalled();
      expect(await screen.findByRole('alert')).toHaveTextContent(
        'max_records must be a whole number between 1 and 5000.'
      );
    }
  });

  it('shows idempotent repeat summary with zero created and unchanged counted in skipped', async () => {
    ingestFeedFixture
      .mockResolvedValueOnce({ status: 200, data: makeIngestionBody() })
      .mockResolvedValueOnce({
        status: 200,
        data: makeIngestionBody({
          created: 0,
          updated: 0,
          skipped: 6,
          unchanged_records: 5,
          duplicate_records: 1,
          indicators_created: 0,
          indicators_reused: 5,
          provenance_refs_created: 0,
          summary: {
            ...makeIngestionBody().summary,
            created: 0,
            skipped: 6,
            unchanged_records: 5,
            indicators_created: 0,
            indicators_reused: 5,
          },
        }),
      });

    renderPage();
    await confirmIngestion();
    await screen.findByTestId('ingestion-results');
    await waitFor(() => expect(screen.getByTestId('ingest-count-created')).toHaveTextContent('5'));

    fireEvent.click(screen.getByRole('button', { name: /ingest fixture/i }));
    fireEvent.click(screen.getByRole('button', { name: /confirm ingestion/i }));
    await waitFor(() => expect(ingestFeedFixture).toHaveBeenCalledTimes(2));
    await waitFor(() => expect(screen.getByTestId('ingest-count-created')).toHaveTextContent('0'));
    expect(screen.getByTestId('ingest-count-skipped')).toHaveTextContent('6');
    expect(screen.getByTestId('ingestion-results')).toHaveTextContent('0 new · 5 reused');
    expect(screen.getByTestId('ingestion-results')).toHaveTextContent('unchanged 5');
  });

  it('displays expired and invalid fixture summaries with exact counts and error details', async () => {
    ingestFeedFixture
      .mockResolvedValueOnce({
        status: 200,
        data: makeIngestionBody({
          fixture: 'threatfox_expired_fixture',
          created: 1,
          expired: 2,
          skipped: 0,
          duplicate_records: 0,
          total_source_records: 3,
          expired_records: 2,
          indicators_created: 1,
          indicators_reused: 0,
          provenance_refs_created: 1,
        }),
      })
      .mockResolvedValueOnce({
        status: 200,
        data: makeIngestionBody({
          fixture: 'threatfox_invalid_records_fixture',
          created: 1,
          invalid: 16,
          invalid_records: 16,
          unsupported_records: 2,
          other_invalid_records: 14,
          skipped: 0,
          duplicate_records: 0,
          total_source_records: 17,
          indicators_created: 1,
          indicators_reused: 0,
          provenance_refs_created: 1,
          errors: ['Record 0: confidence_level must be between 0 and 100.', 'Record 8: Unsupported ThreatFox ioc_type'],
          invalid_details: [
            { record_index: 8, category: 'unsupported_ioc_type', message: 'Record 8: Unsupported ThreatFox ioc_type' },
            { record_index: 0, category: 'validation_error', message: 'Record 0: confidence_level must be between 0 and 100.' },
          ],
        }),
      });

    renderPage();
    fireEvent.change(await screen.findByLabelText('Fictional fixture'), {
      target: { value: 'threatfox_expired_fixture' },
    });
    await confirmIngestion();
    await screen.findByTestId('ingestion-results');
    expect(ingestFeedFixture).toHaveBeenNthCalledWith(1, 'threatfox', {
      mode: 'fixture',
      fixture: 'threatfox_expired_fixture',
    });
    expect(screen.getByTestId('ingest-count-created')).toHaveTextContent('1');
    expect(screen.getByTestId('ingest-count-expired')).toHaveTextContent('2');

    fireEvent.change(screen.getByLabelText('Fictional fixture'), {
      target: { value: 'threatfox_invalid_records_fixture' },
    });
    expect(screen.queryByTestId('ingestion-results')).not.toBeInTheDocument();
    await confirmIngestion();
    await screen.findByTestId('ingestion-results');
    expect(ingestFeedFixture).toHaveBeenNthCalledWith(2, 'threatfox', {
      mode: 'fixture',
      fixture: 'threatfox_invalid_records_fixture',
    });
    expect(screen.getByTestId('ingest-count-invalid')).toHaveTextContent('16');
    expect(screen.getByTestId('ingestion-results')).toHaveTextContent('unsupported 2');
    expect(screen.getByLabelText('Ingestion errors')).toHaveTextContent('Record 0: confidence_level must be between 0 and 100.');
    expect(screen.getByLabelText('Ingestion invalid details')).toHaveTextContent('unsupported_ioc_type');
  });

  it('displays structured HTTP 400 malformed document response with zero counts and zero-write notice', async () => {
    const malformedBody = makeIngestionBody({
      valid: false,
      ingestion_performed: false,
      document_rejected: true,
      fixture: 'threatfox_malformed_fixture',
      created: 0,
      updated: 0,
      skipped: 0,
      expired: 0,
      invalid: 0,
      failed: 0,
      total_source_records: 0,
      indicators_created: 0,
      indicators_reused: 0,
      provenance_refs_created: 0,
      errors: ["data must be a list of records, got str for 'threatfox_malformed_fixture'."],
    });
    ingestFeedFixture.mockRejectedValue({ response: { status: 400, data: malformedBody } });

    renderPage();
    fireEvent.change(await screen.findByLabelText('Fictional fixture'), {
      target: { value: 'threatfox_malformed_fixture' },
    });
    await confirmIngestion();

    const results = await screen.findByTestId('ingestion-results');
    expect(within(results).getByText('HTTP 400')).toBeInTheDocument();
    expect(within(results).getByText('Ingestion document rejected')).toBeInTheDocument();
    expect(results).toHaveTextContent('Zero database writes were performed');
    for (const key of ['created', 'updated', 'skipped', 'expired', 'invalid', 'failed']) {
      expect(within(results).getByTestId(`ingest-count-${key}`)).toHaveTextContent('0');
    }
    expect(within(results).getByLabelText('Ingestion errors')).toHaveTextContent(
      "data must be a list of records, got str for 'threatfox_malformed_fixture'."
    );
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('handles permission denied 403, serializer 400, and partial failure 200 responses', async () => {
    ingestFeedFixture
      .mockRejectedValueOnce({ response: { status: 403, data: { detail: 'Forbidden' } } })
      .mockRejectedValueOnce({
        response: { status: 400, data: { fixture: 'Fixture does not belong to this feed source.' } },
      })
      .mockResolvedValueOnce({
        status: 200,
        data: makeIngestionBody({
          created: 4,
          failed: 1,
          partial_failure: true,
          failed_details: [{ external_id: 'broken.example.com', message: 'simulated UNIQUE constraint failure' }],
        }),
      });

    renderPage();
    await confirmIngestion();
    const permAlert = await screen.findByRole('alert');
    expect(permAlert).toHaveTextContent('Fixture ingestion failed (HTTP 403)');
    expect(permAlert).toHaveTextContent('Permission denied (HTTP 403)');
    expect(screen.queryByTestId('ingestion-results')).not.toBeInTheDocument();

    await confirmIngestion();
    await waitFor(() => expect(ingestFeedFixture).toHaveBeenCalledTimes(2));
    expect(await screen.findByRole('alert')).toHaveTextContent('fixture: Fixture does not belong to this feed source.');
    expect(screen.queryByTestId('ingestion-results')).not.toBeInTheDocument();

    await confirmIngestion();
    const results = await screen.findByTestId('ingestion-results');
    await waitFor(() => expect(screen.getByTestId('ingest-count-failed')).toHaveTextContent('1'));
    expect(results).toHaveTextContent('Partial failure: 1 record(s) failed local database write');
    expect(screen.getByLabelText('Ingestion failed records')).toHaveTextContent('broken.example.com');
  });

  it('shows loading state while ingestion is pending and disables buttons until resolved', async () => {
    let resolveIngest;
    ingestFeedFixture.mockReturnValue(
      new Promise((resolve) => {
        resolveIngest = resolve;
      })
    );

    renderPage();
    fireEvent.click(await screen.findByRole('button', { name: /ingest fixture/i }));
    fireEvent.click(screen.getByRole('button', { name: /confirm ingestion/i }));

    expect(await screen.findByRole('button', { name: /ingesting fixture/i })).toBeDisabled();
    expect(screen.getByRole('button', { name: /preview fixture/i })).toBeDisabled();
    expect(screen.getByText(/Ingestion in progress/)).toBeInTheDocument();
    expect(ingestFeedFixture).toHaveBeenCalledTimes(1);

    resolveIngest({ status: 200, data: makeIngestionBody() });
    await screen.findByTestId('ingestion-results');
    expect(screen.getByRole('button', { name: /ingest fixture/i })).toBeEnabled();
  });

  it('clears stale ingestion summary and confirmation when fixture changes', async () => {
    renderPage();
    await confirmIngestion();
    await screen.findByTestId('ingestion-results');

    fireEvent.change(screen.getByLabelText('Fictional fixture'), {
      target: { value: 'threatfox_expired_fixture' },
    });
    expect(screen.queryByTestId('ingestion-results')).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /ingest fixture/i }));
    expect(screen.getByLabelText('Confirm fixture ingestion')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Fictional fixture'), {
      target: { value: 'threatfox_test_fixture' },
    });
    expect(screen.queryByLabelText('Confirm fixture ingestion')).not.toBeInTheDocument();
  });
});

// ---------------------------------------------------------------------------
// Phase 2 Step 7B: AlienVault OTX fixture preview UI regression tests
// Builders below mirror the exact real backend OTX preview response shapes
// (verified against services._otx_preview_result / preview_feed_sync).
// ---------------------------------------------------------------------------

const OTX_FIXTURE_IDS = [
  'otx_test_fixture',
  'otx_invalid_records_fixture',
  'otx_duplicate_records_fixture',
  'otx_malformed_fixture',
  'otx_pagination_fixture',
];

const OTX_META = {
  "source": "alienvault-otx",
  "source_name": "AlienVault OTX",
  "source_identifier": "alienvault-otx",
  "source_enabled": false,
  "mode": "fixture",
  "live": false,
  "fixture_mode": true,
  "preview_only": true,
  "fixture_only": true,
  "sync_supported": false,
  "ingestion_supported": false,
  "attribution_performed": false,
  "query_status": "",
  "attempts": 0,
  "catalog_version": "",
  "date_released": "",
  "http_status": null,
  "retrieved_at": "",
  "source_url": "",
  "confidence_note": "OTX confidence_level values (0-100) are source-reported community scores preserved verbatim in preview metadata; they are not proof of maliciousness, compromise, or threat actor attribution.",
  "disclaimer": "AlienVault OTX is a community-contributed threat intelligence platform whose indicator quality and context vary by pulse author. An OTX listing is not proof of compromise on any system, not proof that an indicator is currently malicious, and never establishes threat actor attribution; analyst review is required.",
  "no_external_api_called": true
};

function makeOtxRecord(overrides = {}) {
  const otxId = overrides.otx_id || '710001';
  const pulseId = overrides.pulse_id || 'aaaaaaaaaaaaaaaaaaaa0001';
  return {
    external_id: 'domain-alpha.example.invalid',
    external_type: 'domain',
    indicator_value: overrides.external_id || 'domain-alpha.example.invalid',
    ioc_type: 'domain',
    otx_id: otxId,
    pulse_id: pulseId,
    tags: ['test-fixture'],
    source: 'AlienVault OTX (test fixture)',
    data_classification: 'simulated',
    provenance_url: `https://example.invalid/otx-fixture/${pulseId}/${otxId}/`,
    confidence_level: 85,
    created: '2026-12-01T08:15:00+00:00',
    modified: null,
    source_first_seen: '2026-12-01T08:15:00+00:00',
    source_last_seen: null,
    fields: {},
    raw_metadata: { otx_id: otxId, pulse_id: pulseId, fixture: true },
    ...overrides,
  };
}

function makeOtxDuplicate(overrides = {}) {
  return {
    ...makeOtxRecord(overrides),
    record_index: overrides.record_index ?? 2,
    category: 'duplicate',
  };
}

const OTX_TEST_RECORD_INPUTS = [
  {
    "external_id": "domain-alpha.example.invalid",
    "external_type": "domain",
    "indicator_value": "domain-alpha.example.invalid",
    "ioc_type": "domain",
    "otx_id": "710001",
    "pulse_id": "aaaaaaaaaaaaaaaaaaaa0001",
    "tags": [
      "test-fixture",
      "fictional"
    ],
    "confidence_level": 85,
    "created": "2026-12-01T08:15:00+00:00",
    "modified": "2026-12-20T12:00:00+00:00",
    "source_first_seen": "2026-12-01T08:15:00+00:00",
    "source_last_seen": "2026-12-20T12:00:00+00:00",
    "provenance_url": "https://example.invalid/otx-fixture/aaaaaaaaaaaaaaaaaaaa0001/710001/"
  },
  {
    "external_id": "192.0.2.44",
    "external_type": "ip",
    "indicator_value": "192.0.2.44",
    "ioc_type": "IPv4",
    "otx_id": "710002",
    "pulse_id": "bbbbbbbbbbbbbbbbbbbb0002",
    "tags": [
      "test-fixture"
    ],
    "confidence_level": 0,
    "created": "2026-12-02T09:30:00+00:00",
    "modified": null,
    "source_first_seen": "2026-12-02T09:30:00+00:00",
    "source_last_seen": null,
    "provenance_url": "https://example.invalid/otx-fixture/bbbbbbbbbbbbbbbbbbbb0002/710002/"
  },
  {
    "external_id": "2001:db8::abcd",
    "external_type": "ip",
    "indicator_value": "2001:db8::abcd",
    "ioc_type": "IPv6",
    "otx_id": "710003",
    "pulse_id": "cccccccccccccccccccc0003",
    "tags": [
      "test-fixture",
      "ipv6"
    ],
    "confidence_level": 100,
    "created": "2026-12-03T08:45:00+00:00",
    "modified": null,
    "source_first_seen": "2026-12-03T08:45:00+00:00",
    "source_last_seen": null,
    "provenance_url": "https://example.invalid/otx-fixture/cccccccccccccccccccc0003/710003/"
  },
  {
    "external_id": "host-beta.example.invalid",
    "external_type": "domain",
    "indicator_value": "host-beta.example.invalid",
    "ioc_type": "hostname",
    "otx_id": "710004",
    "pulse_id": "dddddddddddddddddddd0004",
    "tags": [
      "test-fixture",
      "hostname"
    ],
    "confidence_level": 65,
    "created": "2026-12-04T11:00:00+00:00",
    "modified": "2026-12-04T11:00:00+00:00",
    "source_first_seen": "2026-12-04T11:00:00+00:00",
    "source_last_seen": "2026-12-04T11:00:00+00:00",
    "provenance_url": "https://example.invalid/otx-fixture/dddddddddddddddddddd0004/710004/"
  },
  {
    "external_id": "https://url-gamma.example.invalid/Path/Item?X=1",
    "external_type": "url",
    "indicator_value": "https://url-gamma.example.invalid/Path/Item?X=1",
    "ioc_type": "url",
    "otx_id": "710005",
    "pulse_id": "eeeeeeeeeeeeeeeeeeee0005",
    "tags": [
      "test-fixture",
      "url"
    ],
    "confidence_level": 73,
    "created": "2026-12-05T13:20:30.123456+00:00",
    "modified": null,
    "source_first_seen": "2026-12-05T13:20:30.123456+00:00",
    "source_last_seen": null,
    "provenance_url": "https://example.invalid/otx-fixture/eeeeeeeeeeeeeeeeeeee0005/710005/"
  },
  {
    "external_id": "abababababababababababababababab",
    "external_type": "file_hash",
    "indicator_value": "abababababababababababababababab",
    "ioc_type": "filehash-md5",
    "otx_id": "710006",
    "pulse_id": "ffffffffffffffffffff0006",
    "tags": [
      "test-fixture",
      "hash"
    ],
    "confidence_level": 55,
    "created": "2026-12-06T14:00:00+00:00",
    "modified": null,
    "source_first_seen": "2026-12-06T14:00:00+00:00",
    "source_last_seen": null,
    "provenance_url": "https://example.invalid/otx-fixture/ffffffffffffffffffff0006/710006/"
  },
  {
    "external_id": "cdcdcdcdcdcdcdcdcdcdcdcdcdcdcdcdcdcdcdcd",
    "external_type": "file_hash",
    "indicator_value": "cdcdcdcdcdcdcdcdcdcdcdcdcdcdcdcdcdcdcdcd",
    "ioc_type": "filehash-sha1",
    "otx_id": "710007",
    "pulse_id": "aaaaaaaaaaaaaaaaaaaa0007",
    "tags": [
      "test-fixture",
      "hash"
    ],
    "confidence_level": 60,
    "created": "2026-12-07T15:00:00+00:00",
    "modified": null,
    "source_first_seen": "2026-12-07T15:00:00+00:00",
    "source_last_seen": null,
    "provenance_url": "https://example.invalid/otx-fixture/aaaaaaaaaaaaaaaaaaaa0007/710007/"
  },
  {
    "external_id": "efefefefefefefefefefefefefefefefefefefefefefefefefefefefefefefef",
    "external_type": "file_hash",
    "indicator_value": "efefefefefefefefefefefefefefefefefefefefefefefefefefefefefefefef",
    "ioc_type": "filehash-sha256",
    "otx_id": "710008",
    "pulse_id": "bbbbbbbbbbbbbbbbbbbb0008",
    "tags": [
      "test-fixture",
      "hash"
    ],
    "confidence_level": 91,
    "created": "2026-12-08T16:00:00+00:00",
    "modified": null,
    "source_first_seen": "2026-12-08T16:00:00+00:00",
    "source_last_seen": null,
    "provenance_url": "https://example.invalid/otx-fixture/bbbbbbbbbbbbbbbbbbbb0008/710008/"
  },
  {
    "external_id": "198.51.100.23",
    "external_type": "ip",
    "indicator_value": "198.51.100.23",
    "ioc_type": "IPv4",
    "otx_id": "710009",
    "pulse_id": "cccccccccccccccccccc0009",
    "tags": [
      "test-fixture"
    ],
    "confidence_level": 42,
    "created": "2026-12-09T17:00:00+00:00",
    "modified": null,
    "source_first_seen": "2026-12-09T17:00:00+00:00",
    "source_last_seen": null,
    "provenance_url": "https://example.invalid/otx-fixture/cccccccccccccccccccc0009/710009/"
  }
];
const OTX_INVALID_RECORDS_SPEC = {
  "fixture_title": "[TEST FIXTURE - NOT A REAL ALIENVAULT OTX RECORD] Synthetic invalid OTX record isolation fixture (20 invalid + 1 valid survivor)",
  "declared_count": 21,
  "total_source_records": 21,
  "summary": {
    "records_fetched": 21,
    "records_created": 0,
    "records_updated": 0,
    "records_skipped": 0,
    "records_failed": 20,
    "total_source_records": 21,
    "valid_records": 1,
    "invalid_records": 20,
    "active_records": 1,
    "expired_records": 0,
    "unsupported_records": 3,
    "other_invalid_records": 17,
    "duplicate_records": 0,
    "limit_skipped_records": 0,
    "records_previewed": 1,
    "skipped_records": 0,
    "new_indicators": 0,
    "existing_indicators": 0,
    "records_requiring_updates": 0,
    "unchanged_records": 0
  },
  "classification": {
    "valid_active": 1,
    "valid_expired": 0,
    "invalid": 17,
    "unsupported": 3,
    "duplicate": 0,
    "not_evaluated_limit": 0,
    "total_source_records": 21,
    "evaluated_records": 21,
    "reconciled": true
  },
  "pagination": {
    "count": 21,
    "next": null,
    "previous": null,
    "page": null,
    "limit": null,
    "page_result_count": 21,
    "has_next": false,
    "has_previous": false
  },
  "warnings": [
    "3 record(s) use an unsupported AlienVault OTX indicator type (supported: IPv4, IPv6, domain, hostname, url, filehash-md5, filehash-sha1, filehash-sha256); they are included in invalid_records and itemized in unsupported_records.",
    "17 record(s) failed field or value validation and were excluded from valid results; see errors and invalid_details for indices."
  ],
  "errors": [
    "Record 0: Unsupported AlienVault OTX indicator type; supported types are IPv4, IPv6, domain, hostname, url, filehash-md5, filehash-sha1, filehash-sha256.",
    "Record 1: Unsupported AlienVault OTX indicator type; supported types are IPv4, IPv6, domain, hostname, url, filehash-md5, filehash-sha1, filehash-sha256.",
    "Record 2: Unsupported AlienVault OTX indicator type; supported types are IPv4, IPv6, domain, hostname, url, filehash-md5, filehash-sha1, filehash-sha256.",
    "Record 3: confidence_level must be between 0 and 100.",
    "Record 4: confidence_level must be between 0 and 100.",
    "Record 5: confidence_level must be an integer between 0 and 100.",
    "Record 6: confidence_level must be an integer between 0 and 100.",
    "Record 7: confidence_level is required.",
    "Record 8: created must be a valid timestamp (YYYY-MM-DD HH:MM:SS).",
    "Record 9: created must be a valid calendar date and time.",
    "Record 10: modified must be on or after created.",
    "Record 11: indicator is required.",
    "Record 12: reference is required.",
    "Record 13: pulse_id is required.",
    "Record 14: id must be a positive integer or numeric string (1-20 digits, no leading zeros).",
    "Record 15: pulse_id must be a 24-character hexadecimal string.",
    "Record 16: fixture reference must exactly match the canonical AlienVault OTX provenance URL for this pulse_id and id.",
    "Record 17: domain indicator must be a valid domain name of at most 253 characters.",
    "Record 18: indicator must be a valid bare IPv4 address.",
    "Record 19: url indicator must be a valid http or https URL."
  ],
  "notices": [],
  "invalid_details": [
    {
      "record_index": 0,
      "category": "unsupported_ioc_type",
      "message": "Record 0: Unsupported AlienVault OTX indicator type; supported types are IPv4, IPv6, domain, hostname, url, filehash-md5, filehash-sha1, filehash-sha256."
    },
    {
      "record_index": 1,
      "category": "unsupported_ioc_type",
      "message": "Record 1: Unsupported AlienVault OTX indicator type; supported types are IPv4, IPv6, domain, hostname, url, filehash-md5, filehash-sha1, filehash-sha256."
    },
    {
      "record_index": 2,
      "category": "unsupported_ioc_type",
      "message": "Record 2: Unsupported AlienVault OTX indicator type; supported types are IPv4, IPv6, domain, hostname, url, filehash-md5, filehash-sha1, filehash-sha256."
    },
    {
      "record_index": 3,
      "category": "validation_error",
      "message": "Record 3: confidence_level must be between 0 and 100."
    },
    {
      "record_index": 4,
      "category": "validation_error",
      "message": "Record 4: confidence_level must be between 0 and 100."
    },
    {
      "record_index": 5,
      "category": "validation_error",
      "message": "Record 5: confidence_level must be an integer between 0 and 100."
    },
    {
      "record_index": 6,
      "category": "validation_error",
      "message": "Record 6: confidence_level must be an integer between 0 and 100."
    },
    {
      "record_index": 7,
      "category": "validation_error",
      "message": "Record 7: confidence_level is required."
    },
    {
      "record_index": 8,
      "category": "validation_error",
      "message": "Record 8: created must be a valid timestamp (YYYY-MM-DD HH:MM:SS)."
    },
    {
      "record_index": 9,
      "category": "validation_error",
      "message": "Record 9: created must be a valid calendar date and time."
    },
    {
      "record_index": 10,
      "category": "validation_error",
      "message": "Record 10: modified must be on or after created."
    },
    {
      "record_index": 11,
      "category": "validation_error",
      "message": "Record 11: indicator is required."
    },
    {
      "record_index": 12,
      "category": "validation_error",
      "message": "Record 12: reference is required."
    },
    {
      "record_index": 13,
      "category": "validation_error",
      "message": "Record 13: pulse_id is required."
    },
    {
      "record_index": 14,
      "category": "validation_error",
      "message": "Record 14: id must be a positive integer or numeric string (1-20 digits, no leading zeros)."
    },
    {
      "record_index": 15,
      "category": "validation_error",
      "message": "Record 15: pulse_id must be a 24-character hexadecimal string."
    },
    {
      "record_index": 16,
      "category": "validation_error",
      "message": "Record 16: fixture reference must exactly match the canonical AlienVault OTX provenance URL for this pulse_id and id."
    },
    {
      "record_index": 17,
      "category": "validation_error",
      "message": "Record 17: domain indicator must be a valid domain name of at most 253 characters."
    },
    {
      "record_index": 18,
      "category": "validation_error",
      "message": "Record 18: indicator must be a valid bare IPv4 address."
    },
    {
      "record_index": 19,
      "category": "validation_error",
      "message": "Record 19: url indicator must be a valid http or https URL."
    }
  ]
};
const OTX_DUP_RECORD_INPUTS = [
  {
    "external_id": "dup-alpha.example.invalid",
    "external_type": "domain",
    "indicator_value": "dup-alpha.example.invalid",
    "ioc_type": "domain",
    "otx_id": "730000",
    "pulse_id": "aaaaaaaaaaaaaaaaaaaa0300",
    "tags": [
      "test-fixture"
    ],
    "confidence_level": 80,
    "created": "2026-12-11T08:00:00+00:00",
    "modified": null,
    "source_first_seen": "2026-12-11T08:00:00+00:00",
    "source_last_seen": null,
    "provenance_url": "https://example.invalid/otx-fixture/aaaaaaaaaaaaaaaaaaaa0300/730000/"
  },
  {
    "external_id": "192.0.2.88",
    "external_type": "ip",
    "indicator_value": "192.0.2.88",
    "ioc_type": "IPv4",
    "otx_id": "730001",
    "pulse_id": "aaaaaaaaaaaaaaaaaaaa0301",
    "tags": [
      "test-fixture"
    ],
    "confidence_level": 60,
    "created": "2026-12-11T09:00:00+00:00",
    "modified": null,
    "source_first_seen": "2026-12-11T09:00:00+00:00",
    "source_last_seen": null,
    "provenance_url": "https://example.invalid/otx-fixture/aaaaaaaaaaaaaaaaaaaa0301/730001/"
  },
  {
    "external_id": "https://dup-beta.example.invalid/a?x=1",
    "external_type": "url",
    "indicator_value": "https://dup-beta.example.invalid/a?x=1",
    "ioc_type": "url",
    "otx_id": "730003",
    "pulse_id": "aaaaaaaaaaaaaaaaaaaa0303",
    "tags": [
      "test-fixture"
    ],
    "confidence_level": 70,
    "created": "2026-12-11T10:00:00+00:00",
    "modified": null,
    "source_first_seen": "2026-12-11T10:00:00+00:00",
    "source_last_seen": null,
    "provenance_url": "https://example.invalid/otx-fixture/aaaaaaaaaaaaaaaaaaaa0303/730003/"
  },
  {
    "external_id": "dededededededededededededededede",
    "external_type": "file_hash",
    "indicator_value": "dededededededededededededededede",
    "ioc_type": "filehash-md5",
    "otx_id": "730005",
    "pulse_id": "aaaaaaaaaaaaaaaaaaaa0305",
    "tags": [
      "test-fixture"
    ],
    "confidence_level": 65,
    "created": "2026-12-11T11:00:00+00:00",
    "modified": null,
    "source_first_seen": "2026-12-11T11:00:00+00:00",
    "source_last_seen": null,
    "provenance_url": "https://example.invalid/otx-fixture/aaaaaaaaaaaaaaaaaaaa0305/730005/"
  },
  {
    "external_id": "2001:db8::9999",
    "external_type": "ip",
    "indicator_value": "2001:db8::9999",
    "ioc_type": "IPv6",
    "otx_id": "730007",
    "pulse_id": "aaaaaaaaaaaaaaaaaaaa0307",
    "tags": [
      "test-fixture"
    ],
    "confidence_level": 55,
    "created": "2026-12-11T12:00:00+00:00",
    "modified": null,
    "source_first_seen": "2026-12-11T12:00:00+00:00",
    "source_last_seen": null,
    "provenance_url": "https://example.invalid/otx-fixture/aaaaaaaaaaaaaaaaaaaa0307/730007/"
  }
];
const OTX_DUP_ITEMS_INPUT = [
  {
    "external_id": "dup-alpha.example.invalid",
    "external_type": "domain",
    "indicator_value": "dup-alpha.example.invalid",
    "ioc_type": "hostname",
    "otx_id": "730002",
    "pulse_id": "bbbbbbbbbbbbbbbbbbbb0302",
    "tags": [
      "test-fixture"
    ],
    "confidence_level": 30,
    "created": "2026-12-12T08:00:00+00:00",
    "modified": null,
    "source_first_seen": "2026-12-12T08:00:00+00:00",
    "source_last_seen": null,
    "provenance_url": "https://example.invalid/otx-fixture/bbbbbbbbbbbbbbbbbbbb0302/730002/",
    "record_index": 2,
    "category": "duplicate"
  },
  {
    "external_id": "https://dup-beta.example.invalid/a?x=1",
    "external_type": "url",
    "indicator_value": "https://dup-beta.example.invalid/a?x=1",
    "ioc_type": "url",
    "otx_id": "730004",
    "pulse_id": "bbbbbbbbbbbbbbbbbbbb0304",
    "tags": [
      "test-fixture"
    ],
    "confidence_level": 20,
    "created": "2026-12-12T09:00:00+00:00",
    "modified": null,
    "source_first_seen": "2026-12-12T09:00:00+00:00",
    "source_last_seen": null,
    "provenance_url": "https://example.invalid/otx-fixture/bbbbbbbbbbbbbbbbbbbb0304/730004/",
    "record_index": 4,
    "category": "duplicate"
  },
  {
    "external_id": "dededededededededededededededede",
    "external_type": "file_hash",
    "indicator_value": "dededededededededededededededede",
    "ioc_type": "filehash-md5",
    "otx_id": "730006",
    "pulse_id": "bbbbbbbbbbbbbbbbbbbb0306",
    "tags": [
      "test-fixture"
    ],
    "confidence_level": 10,
    "created": "2026-12-12T10:00:00+00:00",
    "modified": null,
    "source_first_seen": "2026-12-12T10:00:00+00:00",
    "source_last_seen": null,
    "provenance_url": "https://example.invalid/otx-fixture/bbbbbbbbbbbbbbbbbbbb0306/730006/",
    "record_index": 6,
    "category": "duplicate"
  }
];
const OTX_DUP_META = {
  "fixture_title": "[TEST FIXTURE - NOT A REAL ALIENVAULT OTX RECORD] Canonical duplicate OTX indicator fixture (5 unique + 3 duplicates)",
  "declared_count": 8,
  "total_source_records": 8,
  "summary": {
    "records_fetched": 8,
    "records_created": 0,
    "records_updated": 0,
    "records_skipped": 3,
    "records_failed": 0,
    "total_source_records": 8,
    "valid_records": 5,
    "invalid_records": 0,
    "active_records": 5,
    "expired_records": 0,
    "unsupported_records": 0,
    "other_invalid_records": 0,
    "duplicate_records": 3,
    "limit_skipped_records": 0,
    "records_previewed": 5,
    "skipped_records": 3,
    "new_indicators": 0,
    "existing_indicators": 0,
    "records_requiring_updates": 0,
    "unchanged_records": 0
  },
  "classification": {
    "valid_active": 5,
    "valid_expired": 0,
    "invalid": 0,
    "unsupported": 0,
    "duplicate": 3,
    "not_evaluated_limit": 0,
    "total_source_records": 8,
    "evaluated_records": 8,
    "reconciled": true
  },
  "pagination": {
    "count": 8,
    "next": null,
    "previous": null,
    "page": null,
    "limit": null,
    "page_result_count": 8,
    "has_next": false,
    "has_previous": false
  },
  "warnings": [
    "3 duplicate record(s) skipped by normalized IOC value; the first valid occurrence was kept and duplicate occurrences remain reported in duplicates and notices."
  ],
  "errors": [],
  "notices": [
    "Record 2: duplicate external_id dup-alpha.example.invalid in document.",
    "Record 4: duplicate external_id https://dup-beta.example.invalid/a?x=1 in document.",
    "Record 6: duplicate external_id dededededededededededededededede in document."
  ],
  "invalid_details": []
};
const OTX_MALFORMED_META = {
  "fixture_title": "",
  "declared_count": null,
  "total_source_records": 0,
  "summary": {
    "records_fetched": 0,
    "records_created": 0,
    "records_updated": 0,
    "records_skipped": 0,
    "records_failed": 1,
    "total_source_records": 0,
    "valid_records": 0,
    "invalid_records": 1,
    "active_records": 0,
    "expired_records": 0,
    "unsupported_records": 0,
    "other_invalid_records": 1,
    "duplicate_records": 0,
    "limit_skipped_records": 0,
    "records_previewed": 0,
    "skipped_records": 0,
    "new_indicators": 0,
    "existing_indicators": 0,
    "records_requiring_updates": 0,
    "unchanged_records": 0
  },
  "classification": {
    "valid_active": 0,
    "valid_expired": 0,
    "invalid": 0,
    "unsupported": 0,
    "duplicate": 0,
    "not_evaluated_limit": 0,
    "total_source_records": 0,
    "evaluated_records": 0,
    "reconciled": true
  },
  "pagination": {
    "count": 0,
    "next": null,
    "previous": null,
    "page": null,
    "limit": null,
    "page_result_count": 0,
    "has_next": false,
    "has_previous": false
  },
  "warnings": [],
  "errors": [
    "AlienVault OTX document must contain a 'results' list."
  ],
  "notices": [],
  "invalid_details": []
};
const OTX_PAGE_RECORD_INPUTS = [
  {
    "external_id": "203.0.113.10",
    "external_type": "ip",
    "indicator_value": "203.0.113.10",
    "ioc_type": "IPv4",
    "otx_id": "740001",
    "pulse_id": "aaaaaaaaaaaaaaaaaaaa0401",
    "tags": [
      "test-fixture",
      "page-2"
    ],
    "confidence_level": 45,
    "created": "2026-12-21T00:00:00+00:00",
    "modified": null,
    "source_first_seen": "2026-12-21T00:00:00+00:00",
    "source_last_seen": null,
    "provenance_url": "https://example.invalid/otx-fixture/aaaaaaaaaaaaaaaaaaaa0401/740001/"
  },
  {
    "external_id": "page-two-alpha.example.invalid",
    "external_type": "domain",
    "indicator_value": "page-two-alpha.example.invalid",
    "ioc_type": "domain",
    "otx_id": "740002",
    "pulse_id": "aaaaaaaaaaaaaaaaaaaa0402",
    "tags": [
      "test-fixture",
      "page-2"
    ],
    "confidence_level": 68,
    "created": "2026-12-21T01:00:00+00:00",
    "modified": null,
    "source_first_seen": "2026-12-21T01:00:00+00:00",
    "source_last_seen": null,
    "provenance_url": "https://example.invalid/otx-fixture/aaaaaaaaaaaaaaaaaaaa0402/740002/"
  },
  {
    "external_id": "https://page-two-beta.example.invalid/item?id=2",
    "external_type": "url",
    "indicator_value": "https://page-two-beta.example.invalid/item?id=2",
    "ioc_type": "url",
    "otx_id": "740003",
    "pulse_id": "aaaaaaaaaaaaaaaaaaaa0403",
    "tags": [
      "test-fixture",
      "page-2"
    ],
    "confidence_level": 77,
    "created": "2026-12-21T02:00:00+00:00",
    "modified": null,
    "source_first_seen": "2026-12-21T02:00:00+00:00",
    "source_last_seen": null,
    "provenance_url": "https://example.invalid/otx-fixture/aaaaaaaaaaaaaaaaaaaa0403/740003/"
  },
  {
    "external_id": "efefefefefefefefefefefefefefefefefefefefefefefefefefefefefefefef",
    "external_type": "file_hash",
    "indicator_value": "efefefefefefefefefefefefefefefefefefefefefefefefefefefefefefefef",
    "ioc_type": "filehash-sha256",
    "otx_id": "740004",
    "pulse_id": "aaaaaaaaaaaaaaaaaaaa0404",
    "tags": [
      "test-fixture",
      "page-2"
    ],
    "confidence_level": 88,
    "created": "2026-12-21T03:00:00+00:00",
    "modified": null,
    "source_first_seen": "2026-12-21T03:00:00+00:00",
    "source_last_seen": null,
    "provenance_url": "https://example.invalid/otx-fixture/aaaaaaaaaaaaaaaaaaaa0404/740004/"
  }
];
const OTX_PAGE_META = {
  "fixture_title": "[TEST FIXTURE - NOT A REAL ALIENVAULT OTX RECORD] Fictional page 2 of paginated OTX indicators (next link must never be followed)",
  "declared_count": 57,
  "total_source_records": 4,
  "summary": {
    "records_fetched": 4,
    "records_created": 0,
    "records_updated": 0,
    "records_skipped": 0,
    "records_failed": 0,
    "total_source_records": 4,
    "valid_records": 4,
    "invalid_records": 0,
    "active_records": 4,
    "expired_records": 0,
    "unsupported_records": 0,
    "other_invalid_records": 0,
    "duplicate_records": 0,
    "limit_skipped_records": 0,
    "records_previewed": 4,
    "skipped_records": 0,
    "new_indicators": 0,
    "existing_indicators": 0,
    "records_requiring_updates": 0,
    "unchanged_records": 0
  },
  "classification": {
    "valid_active": 4,
    "valid_expired": 0,
    "invalid": 0,
    "unsupported": 0,
    "duplicate": 0,
    "not_evaluated_limit": 0,
    "total_source_records": 4,
    "evaluated_records": 4,
    "reconciled": true
  },
  "pagination": {
    "count": 57,
    "next": "https://example.invalid/otx-fixture/pagination/?page=3&limit=25",
    "previous": "https://example.invalid/otx-fixture/pagination/?page=1&limit=25",
    "page": 2,
    "limit": 25,
    "page_result_count": 4,
    "has_next": true,
    "has_previous": true
  },
  "warnings": [],
  "errors": [],
  "notices": [],
  "invalid_details": []
};
const OTX_BOUNDED_INVALID_SPEC = {
  "fixture_title": "[TEST FIXTURE - NOT A REAL ALIENVAULT OTX RECORD] Synthetic invalid OTX record isolation fixture (20 invalid + 1 valid survivor)",
  "declared_count": 21,
  "total_source_records": 21,
  "summary": {
    "records_fetched": 21,
    "records_created": 0,
    "records_updated": 0,
    "records_skipped": 16,
    "records_failed": 5,
    "total_source_records": 21,
    "valid_records": 0,
    "invalid_records": 5,
    "active_records": 0,
    "expired_records": 0,
    "unsupported_records": 3,
    "other_invalid_records": 2,
    "duplicate_records": 0,
    "limit_skipped_records": 16,
    "records_previewed": 0,
    "skipped_records": 16,
    "new_indicators": 0,
    "existing_indicators": 0,
    "records_requiring_updates": 0,
    "unchanged_records": 0
  },
  "classification": {
    "valid_active": 0,
    "valid_expired": 0,
    "invalid": 2,
    "unsupported": 3,
    "duplicate": 0,
    "not_evaluated_limit": 16,
    "total_source_records": 21,
    "evaluated_records": 5,
    "reconciled": true
  },
  "pagination": {
    "count": 21,
    "next": null,
    "previous": null,
    "page": null,
    "limit": null,
    "page_result_count": 21,
    "has_next": false,
    "has_previous": false
  },
  "warnings": [
    "3 record(s) use an unsupported AlienVault OTX indicator type (supported: IPv4, IPv6, domain, hostname, url, filehash-md5, filehash-sha1, filehash-sha256); they are included in invalid_records and itemized in unsupported_records.",
    "2 record(s) failed field or value validation and were excluded from valid results; see errors and invalid_details for indices.",
    "16 source record(s) beyond max_records=5 were not evaluated (bounded preview) and are counted in limit_skipped_records."
  ],
  "errors": [
    "Record 0: Unsupported AlienVault OTX indicator type; supported types are IPv4, IPv6, domain, hostname, url, filehash-md5, filehash-sha1, filehash-sha256.",
    "Record 1: Unsupported AlienVault OTX indicator type; supported types are IPv4, IPv6, domain, hostname, url, filehash-md5, filehash-sha1, filehash-sha256.",
    "Record 2: Unsupported AlienVault OTX indicator type; supported types are IPv4, IPv6, domain, hostname, url, filehash-md5, filehash-sha1, filehash-sha256.",
    "Record 3: confidence_level must be between 0 and 100.",
    "Record 4: confidence_level must be between 0 and 100."
  ],
  "notices": [
    "Bounded processing: skipped 16 record(s) beyond max_records=5."
  ],
  "invalid_details": [
    {
      "record_index": 0,
      "category": "unsupported_ioc_type",
      "message": "Record 0: Unsupported AlienVault OTX indicator type; supported types are IPv4, IPv6, domain, hostname, url, filehash-md5, filehash-sha1, filehash-sha256."
    },
    {
      "record_index": 1,
      "category": "unsupported_ioc_type",
      "message": "Record 1: Unsupported AlienVault OTX indicator type; supported types are IPv4, IPv6, domain, hostname, url, filehash-md5, filehash-sha1, filehash-sha256."
    },
    {
      "record_index": 2,
      "category": "unsupported_ioc_type",
      "message": "Record 2: Unsupported AlienVault OTX indicator type; supported types are IPv4, IPv6, domain, hostname, url, filehash-md5, filehash-sha1, filehash-sha256."
    },
    {
      "record_index": 3,
      "category": "validation_error",
      "message": "Record 3: confidence_level must be between 0 and 100."
    },
    {
      "record_index": 4,
      "category": "validation_error",
      "message": "Record 4: confidence_level must be between 0 and 100."
    }
  ]
};

const OTX_TEST_SPEC = {
  "fixture_title": "[TEST FIXTURE - NOT A REAL ALIENVAULT OTX RECORD] Fictional valid OTX indicator page for local validation only",
  "declared_count": 9,
  "total_source_records": 9,
  "summary": {
    "records_fetched": 9,
    "records_created": 0,
    "records_updated": 0,
    "records_skipped": 0,
    "records_failed": 0,
    "total_source_records": 9,
    "valid_records": 9,
    "invalid_records": 0,
    "active_records": 9,
    "expired_records": 0,
    "unsupported_records": 0,
    "other_invalid_records": 0,
    "duplicate_records": 0,
    "limit_skipped_records": 0,
    "records_previewed": 9,
    "skipped_records": 0,
    "new_indicators": 0,
    "existing_indicators": 0,
    "records_requiring_updates": 0,
    "unchanged_records": 0
  },
  "classification": {
    "valid_active": 9,
    "valid_expired": 0,
    "invalid": 0,
    "unsupported": 0,
    "duplicate": 0,
    "not_evaluated_limit": 0,
    "total_source_records": 9,
    "evaluated_records": 9,
    "reconciled": true
  },
  "pagination": {
    "count": 9,
    "next": null,
    "previous": null,
    "page": 1,
    "limit": 50,
    "page_result_count": 9,
    "has_next": false,
    "has_previous": false
  },
  "warnings": [],
  "errors": [],
  "notices": [],
  "invalid_details": []
};
const OTX_FIXTURE_VALID = {
  otx_test_fixture: true,
  otx_invalid_records_fixture: true,
  otx_duplicate_records_fixture: true,
  otx_malformed_fixture: false,
  otx_pagination_fixture: true,
};

const OTX_FIXTURE_SPECS = {
  otx_test_fixture: {
    ...OTX_TEST_SPEC,
    records: () => OTX_TEST_RECORD_INPUTS.map((item) => makeOtxRecord(item)),
    duplicates: () => [],
  },
  otx_invalid_records_fixture: {
    ...OTX_INVALID_RECORDS_SPEC,
    records: () => [makeOtxRecord({ external_id: 'valid-survivor.example.invalid', indicator_value: 'valid-survivor.example.invalid', otx_id: '719999', pulse_id: 'ffffffffffffffffffff9999', tags: ['test-fixture', 'survivor'], confidence_level: 50, created: '2026-12-15T12:00:00+00:00', provenance_url: 'https://example.invalid/otx-fixture/ffffffffffffffffffff9999/719999/' })],
    duplicates: () => [],
  },
  otx_duplicate_records_fixture: {
    ...OTX_DUP_META,
    records: () => OTX_DUP_RECORD_INPUTS.map((item) => makeOtxRecord(item)),
    duplicates: () => OTX_DUP_ITEMS_INPUT.map((item) => makeOtxDuplicate(item)),
  },
  otx_malformed_fixture: {
    ...OTX_MALFORMED_META,
    records: () => [],
    duplicates: () => [],
  },
  otx_pagination_fixture: {
    ...OTX_PAGE_META,
    records: () => OTX_PAGE_RECORD_INPUTS.map((item) => makeOtxRecord(item)),
    duplicates: () => [],
  },
};

function makeOtxPreviewBody(fixture = 'otx_test_fixture', overrides = {}) {
  const spec = OTX_FIXTURE_SPECS[fixture] || OTX_FIXTURE_SPECS.otx_test_fixture;
  return {
    ...OTX_META,
    valid: OTX_FIXTURE_VALID[fixture] ?? true,
    fixture,
    fixture_title: spec.fixture_title,
    declared_count: spec.declared_count,
    total_source_records: spec.total_source_records,
    summary: { ...spec.summary },
    classification: { ...spec.classification },
    pagination: { ...spec.pagination },
    warnings: [...spec.warnings],
    errors: [...spec.errors],
    notices: [...spec.notices],
    invalid_details: spec.invalid_details.map((item) => ({ ...item })),
    records: spec.records(),
    duplicates: spec.duplicates(),
    to_create: [],
    to_update: [],
    unchanged: [],
    ...overrides,
  };
}

function makeOtxBoundedInvalidBody() {
  const spec = OTX_BOUNDED_INVALID_SPEC;
  return makeOtxPreviewBody('otx_invalid_records_fixture', {
    fixture_title: spec.fixture_title,
    declared_count: spec.declared_count,
    total_source_records: spec.total_source_records,
    summary: { ...spec.summary },
    classification: { ...spec.classification },
    pagination: { ...spec.pagination },
    warnings: [...spec.warnings],
    errors: [...spec.errors],
    notices: [...spec.notices],
    invalid_details: spec.invalid_details.map((item) => ({ ...item })),
    records: [],
  });
}

// Exact non-OTX response shapes from real backend preview_feed_sync (zero writes).
function makeRealCisaPreviewBody() {
  return {
  "source": "cisa-kev",
  "source_enabled": false,
  "mode": "fixture",
  "live": false,
  "fixture": "cisa_kev_test_fixture",
  "valid": true,
  "catalog_version": "2099-01-01-TEST-FIXTURE-NOT-REAL",
  "date_released": "2099-01-01",
  "declared_count": 3,
  "total_source_records": 3,
  "retrieved_at": "",
  "source_url": "",
  "http_status": null,
  "attempts": 0,
  "summary": {
    "records_fetched": 3,
    "records_created": 3,
    "records_updated": 0,
    "records_skipped": 0,
    "records_failed": 0,
    "total_source_records": 3,
    "valid_records": 3,
    "invalid_records": 0,
    "new_cves": 3,
    "existing_cves": 0,
    "records_requiring_updates": 0,
    "skipped_records": 0,
    "unchanged_records": 0
  },
  "errors": [],
  "notices": [],
  "to_create": [
    {
      "cve_id": "CVE-2099-9001",
      "external_id": "CVE-2099-9001",
      "external_type": "cve",
      "source": "CISA KEV (test fixture)",
      "data_classification": "simulated",
      "provenance_url": "https://example.invalid/cisa-kev-fixture/CVE-2099-9001",
      "fields": {
        "source": "CISA KEV (test fixture)",
        "vendor_project": "Example Corp (Test Fixture)",
        "product": "FixtureWidget 2099",
        "vulnerability_name": "Example Corp FixtureWidget 2099 Test Vulnerability",
        "vulnerability_description": "[TEST FIXTURE - NOT A REAL CISA KEV RECORD] Fictional buffer handling issue in a test-only product.",
        "required_action": "[TEST FIXTURE - NOT A REAL CISA KEV RECORD] [TEST FIXTURE] Apply the fictional 2099.01 security update or discontinue use.",
        "notes": "[TEST FIXTURE - NOT A REAL CISA KEV RECORD] Created for local connector validation; never represents a real CISA entry.",
        "date_added": "2099-01-01",
        "due_date": "2099-01-15",
        "known_ransomware_campaign_use": "yes",
        "raw_metadata": {
          "fixture": true,
          "cwes": [
            79,
            89
          ],
          "forensicTriage": "[TEST FIXTURE] Review fictional application logs only."
        },
        "source_first_seen": "2099-01-01T00:00:00+00:00",
        "source_last_seen": "2099-01-01T00:00:00+00:00",
        "source_reference_url": "https://example.invalid/cisa-kev-fixture/CVE-2099-9001"
      },
      "existing_vulnerability": false,
      "existing_provenance_ref": false
    },
    {
      "cve_id": "CVE-2099-9002",
      "external_id": "CVE-2099-9002",
      "external_type": "cve",
      "source": "CISA KEV (test fixture)",
      "data_classification": "simulated",
      "provenance_url": "https://example.invalid/cisa-kev-fixture/CVE-2099-9002",
      "fields": {
        "source": "CISA KEV (test fixture)",
        "vendor_project": "Sample Systems (Test Fixture)",
        "product": "Sample Gateway",
        "vulnerability_name": "Sample Gateway Test Authentication Bypass",
        "vulnerability_description": "[TEST FIXTURE - NOT A REAL CISA KEV RECORD] Fictional authentication bypass for local ingestion testing.",
        "required_action": "[TEST FIXTURE - NOT A REAL CISA KEV RECORD] [TEST FIXTURE] Apply fictional configuration guidance.",
        "notes": "[TEST FIXTURE - NOT A REAL CISA KEV RECORD] Keyless fixture with numeric ransomware-use mapping.",
        "date_added": "2098-12-20",
        "due_date": "2099-01-10",
        "known_ransomware_campaign_use": "no",
        "raw_metadata": {
          "fixture": true,
          "cwes": [
            287
          ]
        },
        "source_first_seen": "2098-12-20T00:00:00+00:00",
        "source_last_seen": "2099-01-01T00:00:00+00:00",
        "source_reference_url": "https://example.invalid/cisa-kev-fixture/CVE-2099-9002"
      },
      "existing_vulnerability": false,
      "existing_provenance_ref": false
    },
    {
      "cve_id": "CVE-2099-9003",
      "external_id": "CVE-2099-9003",
      "external_type": "cve",
      "source": "CISA KEV (test fixture)",
      "data_classification": "simulated",
      "provenance_url": "https://example.invalid/cisa-kev-fixture/CVE-2099-9003",
      "fields": {
        "source": "CISA KEV (test fixture)",
        "vendor_project": "Placeholder Org (Test Fixture)",
        "vulnerability_name": "Placeholder Org Minimal Test Entry",
        "notes": "[TEST FIXTURE - NOT A REAL CISA KEV RECORD] Minimal test entry with only a subset of KEV fields.",
        "date_added": "2098-11-05",
        "known_ransomware_campaign_use": "unknown",
        "raw_metadata": {
          "fixture": true
        },
        "source_first_seen": "2098-11-05T00:00:00+00:00",
        "source_last_seen": "2099-01-01T00:00:00+00:00",
        "source_reference_url": "https://example.invalid/cisa-kev-fixture/CVE-2099-9003"
      },
      "existing_vulnerability": false,
      "existing_provenance_ref": false
    }
  ],
  "to_update": [],
  "unchanged": [],
  "disclaimer": "CISA KEV lists publicly known exploited vulnerabilities. A listing does not indicate whether any local system is vulnerable, nor attribute the CVE to any threat actor; analyst review is required.",
  "no_external_api_called": true
};
}

function makeRealUrlhausPreviewBody() {
  return {
  "source": "urlhaus",
  "source_enabled": false,
  "mode": "fixture",
  "live": false,
  "fixture": "urlhaus_test_fixture",
  "valid": true,
  "query_status": "ok",
  "catalog_version": "",
  "date_released": "",
  "declared_count": 4,
  "total_source_records": 4,
  "retrieved_at": "",
  "source_url": "",
  "http_status": null,
  "attempts": 0,
  "auth_key_configured": true,
  "summary": {
    "records_fetched": 3,
    "records_created": 3,
    "records_updated": 0,
    "records_skipped": 1,
    "records_failed": 0,
    "total_source_records": 4,
    "valid_records": 3,
    "invalid_records": 0,
    "new_indicators": 3,
    "existing_indicators": 0,
    "records_requiring_updates": 0,
    "skipped_records": 1,
    "unchanged_records": 0
  },
  "errors": [],
  "notices": [
    "Record 1: duplicate external_id http://malware-fixture.example.invalid/dropper/fixture-only.bin in document."
  ],
  "to_create": [
    {
      "external_id": "http://malware-fixture.example.invalid/dropper/fixture-only.bin",
      "external_type": "url",
      "indicator_value": "http://malware-fixture.example.invalid/dropper/fixture-only.bin",
      "source": "URLhaus (test fixture)",
      "data_classification": "simulated",
      "provenance_url": "https://example.invalid/urlhaus-fixture/209901/",
      "fields": {
        "source": "URLhaus (test fixture)",
        "provenance_url": "https://example.invalid/urlhaus-fixture/209901/",
        "raw_metadata": {
          "fixture": true,
          "original_url": "http://malware-fixture.example.invalid/dropper/fixture-only.bin",
          "urlhaus_id": "209901",
          "url_status": "offline",
          "host": "malware-fixture.example.invalid",
          "threat": "malware_download",
          "tags": [
            "fixture-tag",
            "test-only"
          ],
          "blacklists": {
            "surbl": "not listed",
            "spamhaus_dbl": "not listed"
          },
          "larted": true
        }
      },
      "existing_indicator": false,
      "existing_provenance_ref": false
    },
    {
      "external_id": "https://minimal-fixture.example.invalid/",
      "external_type": "url",
      "indicator_value": "https://minimal-fixture.example.invalid/",
      "source": "URLhaus (test fixture)",
      "data_classification": "simulated",
      "provenance_url": "https://example.invalid/urlhaus-fixture/209903/",
      "fields": {
        "source": "URLhaus (test fixture)",
        "provenance_url": "https://example.invalid/urlhaus-fixture/209903/",
        "raw_metadata": {
          "fixture": true,
          "original_url": "https://minimal-fixture.example.invalid:443/",
          "urlhaus_id": "209903"
        }
      },
      "existing_indicator": false,
      "existing_provenance_ref": false
    },
    {
      "external_id": "https://gate-fixture.example.invalid/landing",
      "external_type": "url",
      "indicator_value": "https://gate-fixture.example.invalid/landing",
      "source": "URLhaus (test fixture)",
      "data_classification": "simulated",
      "provenance_url": "https://example.invalid/urlhaus-fixture/209904/",
      "fields": {
        "source": "URLhaus (test fixture)",
        "provenance_url": "https://example.invalid/urlhaus-fixture/209904/",
        "raw_metadata": {
          "fixture": true,
          "original_url": "https://gate-fixture.example.invalid/landing",
          "urlhaus_id": "209904",
          "url_status": "unknown",
          "host": "gate-fixture.example.invalid",
          "threat": "malware_download",
          "tags": [
            "fixture-gate"
          ],
          "blacklists": {
            "surbl": "listed"
          },
          "larted": false
        }
      },
      "existing_indicator": false,
      "existing_provenance_ref": false
    }
  ],
  "to_update": [],
  "unchanged": [],
  "disclaimer": "URLhaus lists externally reported malware URLs. A listing is not proof that any local system is compromised, nor does it attribute activity to any threat actor; analyst review is required.",
  "no_external_api_called": true
};
}

async function selectOtxSource() {
  const sourceSelect = await screen.findByLabelText('Feed source');
  fireEvent.change(sourceSelect, { target: { value: 'alienvault-otx' } });
  return screen.getByLabelText('Fictional fixture');
}

async function previewOtxFixture(fixture, bodyOrError, { reject = false, status = 200 } = {}) {
  if (reject) {
    previewFeedFixture.mockRejectedValueOnce(bodyOrError || { response: { status, data: {} } });
  } else {
    previewFeedFixture.mockResolvedValueOnce({ status, data: bodyOrError });
  }
  fireEvent.change(screen.getByLabelText('Fictional fixture'), { target: { value: fixture } });
  fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
  await waitFor(() => expect(screen.getByTestId('preview-results')).toBeInTheDocument());
  return screen.getByTestId('preview-results');
}

function statCardValue(title) {
  return screen.getByText(title).closest('.glass-card');
}

function classificationCount(partitionCard, bucketKey, expectedCount) {
  const row = within(partitionCard).getByText(bucketKey).closest('tr');
  expect(within(row).getByText(String(expectedCount))).toBeInTheDocument();
}
describe('FeedManagement AlienVault OTX fixture preview UI', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    setAuth({ isAuthenticated: true, isStaff: true });
    listFeedSources.mockResolvedValue({ data: { results: STAFF_SOURCES } });
    previewFeedFixture.mockImplementation((slug, payload) =>
      Promise.resolve({
        status: 200,
        data: makeOtxPreviewBody(payload?.fixture || 'otx_test_fixture'),
      })
    );
    ingestFeedFixture.mockResolvedValue({ status: 200, data: makeIngestionBody() });
  });

  it('lists AlienVault OTX in the source selector while keeping ThreatFox as default', async () => {
    renderPage();
    const sourceSelect = await screen.findByLabelText('Feed source');
    expect(sourceSelect).toHaveValue('threatfox');
    expect(screen.getByLabelText('Fictional fixture')).toHaveValue('threatfox_test_fixture');

    await waitFor(() => expect(listFeedSources).toHaveBeenCalledWith({ page_size: 100 }));
    expect(
      within(sourceSelect).getByRole('option', { name: 'AlienVault OTX (alienvault-otx) — disabled' })
    ).toBeInTheDocument();

    fireEvent.change(sourceSelect, { target: { value: 'alienvault-otx' } });
    expect(sourceSelect).toHaveValue('alienvault-otx');
    expect(previewFeedFixture).not.toHaveBeenCalled();
  });

  it('keeps AlienVault OTX selectable via fallback when listFeedSources fails', async () => {
    listFeedSources.mockRejectedValueOnce({ response: { status: 500 } });
    renderPage();
    expect(await screen.findByText(/Could not load feed source definitions \(HTTP 500\)/)).toBeInTheDocument();

    const fixtureSelect = await selectOtxSource();
    expect(fixtureSelect).toHaveValue('otx_test_fixture');
    expect(within(fixtureSelect).getAllByRole('option')).toHaveLength(5);

    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
    await screen.findByText('Parsed (OTX results page)');
    expect(previewFeedFixture).toHaveBeenCalledWith('alienvault-otx', {
      mode: 'fixture',
      fixture: 'otx_test_fixture',
    });
  });

  it('includes AlienVault OTX fallback when API source list omits alienvault-otx', async () => {
    listFeedSources.mockResolvedValueOnce({
      data: { results: STAFF_SOURCES.filter((s) => s.slug !== 'alienvault-otx') },
    });
    renderPage();
    await waitFor(() => expect(listFeedSources).toHaveBeenCalledTimes(1));
    await screen.findByLabelText('Feed source');

    const fixtureSelect = await selectOtxSource();
    expect(fixtureSelect).toHaveValue('otx_test_fixture');
    expect(within(fixtureSelect).getAllByRole('option')).toHaveLength(5);
  });

  it('shows exactly the 5 whitelisted OTX fixtures in order and only fixture-only controls', async () => {
    renderPage();
    const fixtureSelect = await selectOtxSource();
    expect(fixtureSelect).toHaveValue('otx_test_fixture');
    expect(fixtureSelect).toBeEnabled();

    const options = within(fixtureSelect).getAllByRole('option');
    expect(options.map((o) => o.getAttribute('value'))).toEqual(OTX_FIXTURE_IDS);
    for (const id of OTX_FIXTURE_IDS) {
      const option = within(fixtureSelect).getByRole('option', { name: new RegExp(`^${id} —`) });
      expect(option.getAttribute('value')).toBe(id);
      expect(option.textContent).toContain(id);
      fireEvent.change(fixtureSelect, { target: { value: id } });
      expect(fixtureSelect).toHaveValue(id);
    }

    // Default OTX description reappears when resetting to first OTX fixture
    fireEvent.change(fixtureSelect, { target: { value: 'otx_test_fixture' } });
    expect(
      screen.getByText(/Fictional valid OTX pulse page \(9 unique IOCs\) covering IPv4, IPv6/)
    ).toBeInTheDocument();

    expect(screen.getByRole('button', { name: /preview fixture/i })).toBeEnabled();
    expect(screen.queryByRole('button', { name: /ingest/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /live/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /fetch/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /sync/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /enable/i })).not.toBeInTheDocument();
    expect(screen.queryByLabelText(/url|auth|api key|token|header/i)).not.toBeInTheDocument();
    expect(screen.getByText(/Fixture ingestion into local models is available for ThreatFox only/)).toBeInTheDocument();
  });

  it('sends alienvault-otx and each of the 5 exact fixture IDs via previewFeedFixture', async () => {
    previewFeedFixture.mockImplementation((slug, payload) => {
      const body = makeOtxPreviewBody(payload.fixture);
      if (payload.fixture === 'otx_malformed_fixture') {
        return Promise.reject({ response: { status: 400, data: body } });
      }
      return Promise.resolve({ status: 200, data: body });
    });

    renderPage();
    await selectOtxSource();

    let expectedCalls = 0;
    for (const fixtureId of OTX_FIXTURE_IDS) {
      expectedCalls += 1;
      previewFeedFixture.mockClear();
      previewFeedFixture.mockImplementationOnce(() => {
        const body = makeOtxPreviewBody(fixtureId);
        return fixtureId === 'otx_malformed_fixture'
          ? Promise.reject({ response: { status: 400, data: body } })
          : Promise.resolve({ status: 200, data: body });
      });

      fireEvent.change(screen.getByLabelText('Fictional fixture'), { target: { value: fixtureId } });
      fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));

      await waitFor(() => expect(previewFeedFixture).toHaveBeenCalledTimes(1));
      expect(previewFeedFixture).toHaveBeenLastCalledWith('alienvault-otx', {
        mode: 'fixture',
        fixture: fixtureId,
      });
      const results = await screen.findByTestId('preview-results');
      expect(within(results).getByText(`${fixtureId} · fixture`)).toBeInTheDocument();
    }

    expect(ingestFeedFixture).not.toHaveBeenCalled();
    expect(listFeedSources).toHaveBeenCalledTimes(1);
  });

  it('sends optional max_records bound on OTX and renders real bounded response counts', async () => {
    previewFeedFixture.mockResolvedValueOnce({ status: 200, data: makeOtxBoundedInvalidBody() });
    renderPage();
    const fixtureSelect = await selectOtxSource();
    fireEvent.change(fixtureSelect, { target: { value: 'otx_invalid_records_fixture' } });
    fireEvent.change(screen.getByLabelText(/Max records bound/), { target: { value: '5' } });

    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
    await screen.findByText('16 skipped by max_records bound');

    expect(previewFeedFixture).toHaveBeenCalledTimes(1);
    expect(previewFeedFixture).toHaveBeenCalledWith('alienvault-otx', {
      mode: 'fixture',
      fixture: 'otx_invalid_records_fixture',
      max_records: 5,
    });

    expect(within(statCardValue('Total records fetched')).getByText('21')).toBeInTheDocument();
    expect(within(statCardValue('Valid records')).getByText('0')).toBeInTheDocument();
    expect(statCardValue('Invalid records')).toHaveTextContent('5');
    expect(statCardValue('Invalid records')).toHaveTextContent('3 unsupported · 2 other invalid');

    const partition = screen.getByText('Classification Partition').closest('section');
    classificationCount(partition, 'valid_active', 0);
    classificationCount(partition, 'invalid', 2);
    classificationCount(partition, 'unsupported', 3);
    classificationCount(partition, 'not_evaluated_limit', 16);
    expect(screen.getByLabelText('Preview warnings')).toHaveTextContent(
      '16 source record(s) beyond max_records=5 were not evaluated (bounded preview) and are counted in limit_skipped_records.'
    );
    expect(ingestFeedFixture).not.toHaveBeenCalled();
  });

  it('renders actual otx_test_fixture response data and binds strictly to response fields', async () => {
    renderPage();
    await selectOtxSource();
    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));

    await screen.findByText('Parsed (OTX results page)');
    const results = screen.getByTestId('preview-results');

    // Source, fixture, mode, status, safety flags from real response
    const sourceCode = within(results).getByText('(alienvault-otx)');
    expect(sourceCode.parentElement).toHaveTextContent('AlienVault OTX (alienvault-otx)');
    expect(within(results).getByText('otx_test_fixture · fixture')).toBeInTheDocument();
    expect(screen.queryByText('Query status')).not.toBeInTheDocument();
    expect(screen.queryByText('not executed / rejected')).not.toBeInTheDocument();
    expect(screen.getByText('enabled=false · API called=false')).toBeInTheDocument();
    expect(within(results).getByText('Valid document')).toBeInTheDocument();
    expect(within(results).getByText('HTTP 200')).toBeInTheDocument();
    expect(within(results).getByText('Mode: fixture')).toBeInTheDocument();

    // Stat cards (all real counts)
    expect(statCardValue('Total records fetched')).toHaveTextContent('Source document entries (declared: 9)');
    expect(within(statCardValue('Total records fetched')).getByText('9')).toBeInTheDocument();
    expect(within(statCardValue('Valid records')).getByText('9')).toBeInTheDocument();
    expect(statCardValue('Valid records')).toHaveTextContent('9 active · 0 expired');
    expect(within(statCardValue('Invalid records')).getByText('0')).toBeInTheDocument();
    expect(within(statCardValue('Duplicate records')).getByText('0')).toBeInTheDocument();

    // Classification partition from real buckets
    const partition = screen.getByText('Classification Partition').closest('section');
    classificationCount(partition, 'valid_active', 9);
    classificationCount(partition, 'valid_expired', 0);
    classificationCount(partition, 'invalid', 0);
    classificationCount(partition, 'unsupported', 0);
    classificationCount(partition, 'duplicate', 0);
    classificationCount(partition, 'not_evaluated_limit', 0);
    expect(within(partition).getByText('Yes')).toBeInTheDocument();
    expect(within(partition).getByText(/OTX preview does not evaluate expiry/)).toBeInTheDocument();

    // All 9 real normalized IOCs rendered as break-all code elements (never links)
    const expectedIocs = [
      'domain-alpha.example.invalid',
      '192.0.2.44',
      '2001:db8::abcd',
      'host-beta.example.invalid',
      'https://url-gamma.example.invalid/Path/Item?X=1',
      'abababababababababababababababab',
      'cdcdcdcdcdcdcdcdcdcdcdcdcdcdcdcdcdcdcdcd',
      'efefefefefefefefefefefefefefefefefefefefefefefefefefefefefefefef',
      '198.51.100.23',
    ];
    const recordsSection = screen.getByText('Normalized IOC Records (9)').closest('section');
    for (const ioc of expectedIocs) {
      const el = within(recordsSection).getByText(ioc);
      expect(el.tagName).toBe('CODE');
      expect(el.className).toContain('break-all');
    }

    // Normalized external_type vs upstream OTX ioc_type, IDs, tags, confidence (including 0)
    const ipRow = within(recordsSection).getByText('192.0.2.44').closest('tr');
    expect(ipRow).toHaveTextContent('ip · OTX type: IPv4 · simulated');
    expect(ipRow).toHaveTextContent('OTX ID: 710002');
    expect(ipRow).toHaveTextContent('Pulse ID: bbbbbbbbbbbbbbbbbbbb0002');
    expect(ipRow).toHaveTextContent('Tags: test-fixture');
    expect(ipRow).toHaveTextContent('0/100');

    const hostnameRow = within(recordsSection).getByText('host-beta.example.invalid').closest('tr');
    expect(hostnameRow).toHaveTextContent('domain · OTX type: hostname · simulated');
    expect(hostnameRow).toHaveTextContent('OTX ID: 710004');
    expect(hostnameRow).toHaveTextContent('Tags: test-fixture, hostname');

    const md5Row = within(recordsSection)
      .getByText('abababababababababababababababab')
      .closest('tr');
    expect(md5Row).toHaveTextContent('file_hash · OTX type: filehash-md5 · simulated');
    expect(md5Row).toHaveTextContent('OTX ID: 710006');

    const sha256Row = within(recordsSection)
      .getByText('efefefefefefefefefefefefefefefefefefefefefefefefefefefefefefefef')
      .closest('tr');
    expect(sha256Row).toHaveTextContent('file_hash · OTX type: filehash-sha256 · simulated');

    // Non-invented OTX fields and preserved disclaimers/notes; non-OTX labels absent
    expect(within(recordsSection).queryByText('Active')).not.toBeInTheDocument();
    expect(within(recordsSection).queryByText('Expired')).not.toBeInTheDocument();
    expect(within(recordsSection).queryByText(/^Label:/)).not.toBeInTheDocument();
    expect(within(results).queryByText(/ThreatFox ID/)).not.toBeInTheDocument();
    expect(within(results).getByText(/Canonical normalized IOC is external_id/)).toBeInTheDocument();
    expect(
      within(results).getByText('https://example.invalid/otx-fixture/aaaaaaaaaaaaaaaaaaaa0001/710001/')
    ).toBeInTheDocument();
    expect(within(results).getByText(OTX_TEST_SPEC.fixture_title)).toBeInTheDocument();
    expect(within(results).getByText(OTX_META.confidence_note)).toBeInTheDocument();
    expect(within(results).getByText(OTX_META.disclaimer)).toBeInTheDocument();
    expect(screen.queryByText(/Parser notices/)).not.toBeInTheDocument();
    expect(within(results).queryAllByRole('link')).toHaveLength(0);
    expect(ingestFeedFixture).not.toHaveBeenCalled();

    // Second response with sentinel API values proves UI renders payload, not fixture-key constants
    previewFeedFixture.mockResolvedValueOnce({
      status: 200,
      data: makeOtxPreviewBody('otx_test_fixture', {
        source_name: 'API Supplied OTX Name',
        declared_count: 1,
        total_source_records: 1,
        summary: {
          ...makeOtxPreviewBody('otx_test_fixture').summary,
          records_fetched: 1,
          valid_records: 1,
          active_records: 1,
        },
        classification: {
          ...makeOtxPreviewBody('otx_test_fixture').classification,
          valid_active: 1,
          total_source_records: 1,
          evaluated_records: 1,
        },
        records: [
          makeOtxRecord({
            external_id: 'api-sentinel.example.invalid',
            indicator_value: 'api-sentinel.example.invalid',
            otx_id: '799999',
            pulse_id: '999999999999999999999999',
            confidence_level: 12,
            tags: ['api-only-tag'],
          }),
        ],
      }),
    });
    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
    const sentinel = await screen.findByText('api-sentinel.example.invalid');
    expect(screen.getByText('Normalized IOC Records (1)')).toBeInTheDocument();
    expect(within(results).queryByText('domain-alpha.example.invalid')).not.toBeInTheDocument();
    expect(sentinel.closest('tr')).toHaveTextContent('OTX ID: 799999');
    expect(sentinel.closest('tr')).toHaveTextContent('Pulse ID: 999999999999999999999999');
    expect(sentinel.closest('tr')).toHaveTextContent('12/100');
    expect(sentinel.closest('tr')).toHaveTextContent('Tags: api-only-tag');
    expect(screen.getByText(/API Supplied OTX Name/)).toBeInTheDocument();
    expect(within(statCardValue('Valid records')).getByText('1')).toBeInTheDocument();
  });

  it('renders otx_duplicate_records_fixture duplicates with OTX IDs and provenance', async () => {
    renderPage();
    await selectOtxSource();
    await previewOtxFixture('otx_duplicate_records_fixture', makeOtxPreviewBody('otx_duplicate_records_fixture'));

    expect(within(statCardValue('Total records fetched')).getByText('8')).toBeInTheDocument();
    expect(within(statCardValue('Valid records')).getByText('5')).toBeInTheDocument();
    expect(within(statCardValue('Invalid records')).getByText('0')).toBeInTheDocument();
    expect(within(statCardValue('Duplicate records')).getByText('3')).toBeInTheDocument();
    expect(statCardValue('Duplicate records')).toHaveTextContent('0 skipped by max_records bound');

    const partition = screen.getByText('Classification Partition').closest('section');
    classificationCount(partition, 'valid_active', 5);
    classificationCount(partition, 'duplicate', 3);

    const dupSection = screen.getByText('Duplicate Records (3)').closest('section');
    expect(within(dupSection).getByText('OTX ID')).toBeInTheDocument();
    expect(within(dupSection).getByText('Source last seen')).toBeInTheDocument();
    expect(within(dupSection).queryByText('ThreatFox ID')).not.toBeInTheDocument();
    expect(within(dupSection).queryByText('Expires at')).not.toBeInTheDocument();

    const dupExpectations = [
      { index: '2', otxId: '730002', ioc: 'dup-alpha.example.invalid', confidence: '30' },
      { index: '4', otxId: '730004', ioc: 'https://dup-beta.example.invalid/a?x=1', confidence: '20' },
      { index: '6', otxId: '730006', ioc: 'dededededededededededededededede', confidence: '10' },
    ];
    for (const item of dupExpectations) {
      const row = within(dupSection).getByText(item.otxId).closest('tr');
      expect(within(row).getByText(item.index)).toBeInTheDocument();
      expect(row).toHaveTextContent(item.ioc);
      expect(row).toHaveTextContent(item.confidence);
    }

    // Kept first occurrences have their own OTX IDs
    const recordsSection = screen.getByText('Normalized IOC Records (5)').closest('section');
    expect(within(recordsSection).getByText('dup-alpha.example.invalid').closest('tr')).toHaveTextContent(
      'OTX ID: 730000'
    );
    expect(
      within(screen.getByTestId('preview-results')).queryByText(/ThreatFox ID/)
    ).not.toBeInTheDocument();

    expect(screen.getByLabelText('Preview warnings')).toHaveTextContent(
      '3 duplicate record(s) skipped by normalized IOC value'
    );
    expect(screen.getByText('Parser notices (3)')).toBeInTheDocument();
    expect(
      screen.getByText('Record 2: duplicate external_id dup-alpha.example.invalid in document.')
    ).toBeInTheDocument();
    expect(screen.getByText('Validation Errors (0)')).toBeInTheDocument();
    expect(screen.getByText('No per-record validation errors.')).toBeInTheDocument();
    expect(ingestFeedFixture).not.toHaveBeenCalled();
  });

  it('renders otx_pagination_fixture metadata with inert next/previous strings never fetched or linked', async () => {
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockImplementation(() => {
      throw new Error('fetch must never be called for pagination');
    });
    try {
      renderPage();
      await selectOtxSource();
      await previewOtxFixture('otx_pagination_fixture', makeOtxPreviewBody('otx_pagination_fixture'));

      const results = screen.getByTestId('preview-results');
      const panel = within(results).getByLabelText('OTX pagination metadata');
      expect(panel).toHaveTextContent(
        'Declared count: 57 · Page: 2 · Limit: 25 · Results on this page: 4 · has_next: true · has_previous: true'
      );
      expect(panel).toHaveTextContent(/Single local page preview only/);

      const nextCode = within(panel).getByText(
        'https://example.invalid/otx-fixture/pagination/?page=3&limit=25'
      );
      const prevCode = within(panel).getByText(
        'https://example.invalid/otx-fixture/pagination/?page=1&limit=25'
      );
      expect(nextCode.tagName).toBe('CODE');
      expect(nextCode.className).toContain('break-all');
      expect(prevCode.tagName).toBe('CODE');
      expect(prevCode.className).toContain('break-all');
      expect(within(panel).queryAllByRole('link')).toHaveLength(0);
      expect(within(results).queryAllByRole('link')).toHaveLength(0);

      // Page-local counts shown honestly (4 fetched of 57 declared), never inflated to 57
      expect(within(statCardValue('Total records fetched')).getByText('4')).toBeInTheDocument();
      expect(statCardValue('Total records fetched')).toHaveTextContent(
        'Source document entries (declared: 57)'
      );
      expect(within(statCardValue('Valid records')).getByText('4')).toBeInTheDocument();

      const recordsSection = screen.getByText('Normalized IOC Records (4)').closest('section');
      for (const ioc of [
        '203.0.113.10',
        'page-two-alpha.example.invalid',
        'https://page-two-beta.example.invalid/item?id=2',
        'efefefefefefefefefefefefefefefefefefefefefefefefefefefefefefefef',
      ]) {
        expect(within(recordsSection).getByText(ioc)).toBeInTheDocument();
      }
      expect(within(recordsSection).getByText('203.0.113.10').closest('tr')).toHaveTextContent(
        'ip · OTX type: IPv4 · simulated'
      );

      // Only the single user-initiated preview call happened — no pagination follow-up requests
      expect(previewFeedFixture).toHaveBeenCalledTimes(1);
      expect(previewFeedFixture).toHaveBeenCalledWith('alienvault-otx', {
        mode: 'fixture',
        fixture: 'otx_pagination_fixture',
      });
      expect(listFeedSources).toHaveBeenCalledTimes(1);
      expect(ingestFeedFixture).not.toHaveBeenCalled();
      expect(fetchSpy).not.toHaveBeenCalled();
    } finally {
      fetchSpy.mockRestore();
    }
  });
  it('renders otx_invalid_records_fixture errors, unsupported breakout, warnings, and survivor', async () => {
    renderPage();
    await selectOtxSource();
    await previewOtxFixture(
      'otx_invalid_records_fixture',
      makeOtxPreviewBody('otx_invalid_records_fixture')
    );

    // Document itself is valid=true in real backend even with 20 invalid records
    expect(screen.getByText('Valid document')).toBeInTheDocument();
    expect(screen.getByText('Parsed (OTX results page)')).toBeInTheDocument();
    expect(screen.getByText('HTTP 200')).toBeInTheDocument();

    expect(within(statCardValue('Total records fetched')).getByText('21')).toBeInTheDocument();
    expect(within(statCardValue('Valid records')).getByText('1')).toBeInTheDocument();
    expect(statCardValue('Valid records')).toHaveTextContent('1 active · 0 expired');
    expect(within(statCardValue('Invalid records')).getByText('20')).toBeInTheDocument();
    expect(statCardValue('Invalid records')).toHaveTextContent('3 unsupported · 17 other invalid');
    expect(within(statCardValue('Duplicate records')).getByText('0')).toBeInTheDocument();

    const partition = screen.getByText('Classification Partition').closest('section');
    classificationCount(partition, 'valid_active', 1);
    classificationCount(partition, 'invalid', 17);
    classificationCount(partition, 'unsupported', 3);
    classificationCount(partition, 'duplicate', 0);
    expect(within(partition).getByText('Yes')).toBeInTheDocument();

    const errorsSection = screen.getByText('Validation Errors (20)').closest('section');
    expect(errorsSection.querySelectorAll('tbody tr')).toHaveLength(20);
    expect(within(errorsSection).getAllByText('Unsupported IOC type')).toHaveLength(3);
    expect(within(errorsSection).getAllByText('Validation error')).toHaveLength(17);

    const sampleMessages = [
      'Record 0: Unsupported AlienVault OTX indicator type; supported types are IPv4, IPv6, domain, hostname, url, filehash-md5, filehash-sha1, filehash-sha256.',
      'Record 3: confidence_level must be between 0 and 100.',
      'Record 7: confidence_level is required.',
      'Record 14: id must be a positive integer or numeric string (1-20 digits, no leading zeros).',
      'Record 19: url indicator must be a valid http or https URL.',
    ];
    for (const msg of sampleMessages) {
      const cell = within(errorsSection).getByText(msg);
      expect(cell.tagName).toBe('TD');
      expect(cell.className).toContain('break-all');
    }

    const warningsList = screen.getByLabelText('Preview warnings');
    expect(warningsList).toHaveTextContent(
      '3 record(s) use an unsupported AlienVault OTX indicator type'
    );
    expect(warningsList).toHaveTextContent('17 record(s) failed field or value validation');

    const recordsSection = screen.getByText('Normalized IOC Records (1)').closest('section');
    const survivorRow = within(recordsSection)
      .getByText('valid-survivor.example.invalid')
      .closest('tr');
    expect(survivorRow).toHaveTextContent('OTX ID: 719999');
    expect(survivorRow).toHaveTextContent('Pulse ID: ffffffffffffffffffff9999');
    expect(survivorRow).toHaveTextContent('Tags: test-fixture, survivor');
    expect(survivorRow).toHaveTextContent('50/100');

    const panel = screen.getByLabelText('OTX pagination metadata');
    expect(panel).toHaveTextContent(/Declared count: 21/);
    expect(panel).toHaveTextContent(/Results on this page: 21/);
    expect(ingestFeedFixture).not.toHaveBeenCalled();
  });

  it('renders otx_malformed_fixture HTTP 400 structured body with Rejected preview status and real error', async () => {
    const body = makeOtxPreviewBody('otx_malformed_fixture');
    previewFeedFixture.mockRejectedValueOnce({ response: { status: 400, data: body } });

    renderPage();
    await selectOtxSource();
    fireEvent.change(screen.getByLabelText('Fictional fixture'), {
      target: { value: 'otx_malformed_fixture' },
    });
    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));

    await screen.findByText('Rejected (invalid document)');
    const results = screen.getByTestId('preview-results');
    expect(previewFeedFixture).toHaveBeenCalledTimes(1);
    expect(previewFeedFixture).toHaveBeenCalledWith('alienvault-otx', {
      mode: 'fixture',
      fixture: 'otx_malformed_fixture',
    });

    expect(within(results).getByText('Invalid document')).toBeInTheDocument();
    expect(within(results).getByText('HTTP 400')).toBeInTheDocument();
    expect(within(results).getByText(/This preview returned HTTP 400/)).toBeInTheDocument();
    expect(screen.queryByText('Parsed (OTX results page)')).not.toBeInTheDocument();
    expect(screen.queryByText('Valid document')).not.toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(within(results).getByText('otx_malformed_fixture · fixture')).toBeInTheDocument();

    expect(screen.getByText('Validation Errors (1)')).toBeInTheDocument();
    const errorItem = screen.getByText("AlienVault OTX document must contain a 'results' list.");
    expect(errorItem.tagName).toBe('LI');
    expect(errorItem.className).toContain('break-all');

    expect(screen.getByText('Normalized IOC Records (0)')).toBeInTheDocument();
    expect(
      screen.getByText('No valid unique IOC records were returned for this document.')
    ).toBeInTheDocument();

    // Renders exact backend summary/bucket values without inventing reconciliation
    expect(within(statCardValue('Total records fetched')).getByText('0')).toBeInTheDocument();
    expect(within(statCardValue('Valid records')).getByText('0')).toBeInTheDocument();
    expect(within(statCardValue('Invalid records')).getByText('1')).toBeInTheDocument();
    const partition = screen.getByText('Classification Partition').closest('section');
    classificationCount(partition, 'invalid', 0);
    classificationCount(partition, 'valid_active', 0);
    expect(ingestFeedFixture).not.toHaveBeenCalled();
  });

  it('handles invalid fixture HTTP 400 serializer/guard errors and local max_records validation', async () => {
    previewFeedFixture.mockRejectedValueOnce({
      response: { status: 400, data: { fixture: ['Select a valid choice.'] } },
    });
    renderPage();
    await selectOtxSource();

    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Preview request failed (HTTP 400)');
    expect(screen.getByRole('alert')).toHaveTextContent('fixture: Select a valid choice.');
    expect(screen.queryByTestId('preview-results')).not.toBeInTheDocument();

    previewFeedFixture.mockRejectedValueOnce({
      response: { status: 400, data: { fixture: 'Fixture does not belong to this feed source.' } },
    });
    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
    await screen.findByText('fixture: Fixture does not belong to this feed source.');
    expect(screen.getByRole('alert')).toHaveTextContent('Preview request failed (HTTP 400)');
    expect(screen.queryByTestId('preview-results')).not.toBeInTheDocument();

    previewFeedFixture.mockRejectedValueOnce({
      response: {
        status: 400,
        data: {
          detail: "Live fetching is implemented only for the 'cisa-kev' and 'urlhaus' sources.",
        },
      },
    });
    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
    await screen.findByText(
      "Live fetching is implemented only for the 'cisa-kev' and 'urlhaus' sources."
    );
    expect(screen.queryByTestId('preview-results')).not.toBeInTheDocument();

    // Out-of-range max_records rejected locally on OTX without calling API
    previewFeedFixture.mockClear();
    const boundInput = screen.getByLabelText(/Max records bound/);
    for (const bad of ['0', '5001', '-3']) {
      fireEvent.change(boundInput, { target: { value: bad } });
      fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
      expect(previewFeedFixture).not.toHaveBeenCalled();
      expect(await screen.findByRole('alert')).toHaveTextContent(
        'max_records must be a whole number between 1 and 5000.'
      );
    }
  });

  it('handles network failures and non-structured HTTP 500/503 errors gracefully and recovers', async () => {
    previewFeedFixture.mockRejectedValueOnce({ message: 'Network Error', request: {} });
    renderPage();
    await selectOtxSource();

    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
    const networkAlert = await screen.findByRole('alert');
    expect(networkAlert).toHaveTextContent('Preview request failed');
    expect(networkAlert).toHaveTextContent(
      'Unable to reach the local feed API. No external feed was contacted.'
    );
    expect(networkAlert).toHaveTextContent('No records were ingested and no database rows were changed.');
    expect(networkAlert).not.toHaveTextContent('HTTP');
    expect(screen.queryByTestId('preview-results')).not.toBeInTheDocument();

    previewFeedFixture.mockRejectedValueOnce({
      response: { status: 500, data: { detail: 'Internal server error while reading fixture.' } },
    });
    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
    await screen.findByText('Internal server error while reading fixture.');
    expect(screen.getByRole('alert')).toHaveTextContent('Preview request failed (HTTP 500)');
    expect(screen.queryByTestId('preview-results')).not.toBeInTheDocument();

    previewFeedFixture.mockRejectedValueOnce({
      response: { status: 503, data: '<html>Service Unavailable</html>' },
    });
    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
    await waitFor(() =>
      expect(screen.getByRole('alert')).toHaveTextContent('Preview request failed (HTTP 503)')
    );
    expect(screen.queryByTestId('preview-results')).not.toBeInTheDocument();

    // Subsequent successful OTX preview clears error state and renders real data
    previewFeedFixture.mockResolvedValueOnce({
      status: 200,
      data: makeOtxPreviewBody('otx_test_fixture'),
    });
    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
    await screen.findByText('Parsed (OTX results page)');
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(screen.getByText('domain-alpha.example.invalid')).toBeInTheDocument();
    expect(ingestFeedFixture).not.toHaveBeenCalled();
  });

  it('handles 401, 403, and 404 API errors without keeping stale OTX results', async () => {
    renderPage();
    await selectOtxSource();
    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
    await screen.findByText('Parsed (OTX results page)');

    previewFeedFixture.mockRejectedValueOnce({ response: { status: 403, data: { detail: 'Forbidden' } } });
    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
    expect(screen.queryByTestId('preview-results')).not.toBeInTheDocument();
    const alert403 = await screen.findByRole('alert');
    expect(alert403).toHaveTextContent('Preview request failed (HTTP 403)');
    expect(alert403).toHaveTextContent(
      'Permission denied (HTTP 403). Feed preview requires an authenticated staff account.'
    );

    previewFeedFixture.mockRejectedValueOnce({
      response: { status: 401, data: { detail: 'Authentication credentials were not provided.' } },
    });
    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
    await screen.findByText(/Permission denied \(HTTP 401\)/);
    expect(screen.getByRole('alert')).toHaveTextContent('Preview request failed (HTTP 401)');
    expect(screen.queryByTestId('preview-results')).not.toBeInTheDocument();

    previewFeedFixture.mockRejectedValueOnce({
      response: { status: 404, data: { detail: 'Unknown feed source slug.' } },
    });
    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
    await screen.findByText('Unknown feed source slug.');
    expect(screen.getByRole('alert')).toHaveTextContent('Preview request failed (HTTP 404)');
    expect(screen.queryByTestId('preview-results')).not.toBeInTheDocument();
    expect(ingestFeedFixture).not.toHaveBeenCalled();
  });

  it('wraps long OTX values with break-all and renders IOCs, tags, and URLs inertly without HTML injection', async () => {
    const longIoc = `long-${'a'.repeat(500)}.example.invalid`;
    const longProv = `https://example.invalid/otx-fixture/${'b'.repeat(400)}`;
    const longTag = `tag-${'c'.repeat(300)}`;
    const xssTag = '<img src=x onerror="window.__otxXss=1">';
    const longError = `Record 0: ${'D'.repeat(600)}`;
    const longNext = `https://example.invalid/otx-fixture/pagination/?cursor=${'e'.repeat(400)}`;

    previewFeedFixture.mockResolvedValueOnce({
      status: 200,
      data: makeOtxPreviewBody('otx_test_fixture', {
        records: [
          makeOtxRecord({
            external_id: longIoc,
            indicator_value: longIoc,
            provenance_url: longProv,
            tags: [xssTag, longTag],
          }),
        ],
        invalid_details: [{ record_index: 0, category: 'validation_error', message: longError }],
        pagination: {
          count: 57,
          next: longNext,
          previous: null,
          page: 2,
          limit: 25,
          page_result_count: 1,
          has_next: true,
          has_previous: false,
        },
        created: 42,
        updated: 7,
      }),
    });

    renderPage();
    await selectOtxSource();
    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));

    const iocCode = await screen.findByText(longIoc);
    expect(iocCode.tagName).toBe('CODE');
    expect(iocCode.className).toContain('break-all');

    const provCode = screen.getByText(longProv);
    expect(provCode.tagName).toBe('CODE');
    expect(provCode.className).toContain('break-all');

    const errCell = screen.getByText(longError);
    expect(errCell.tagName).toBe('TD');
    expect(errCell.className).toContain('break-all');

    const nextCode = screen.getByText(longNext);
    expect(nextCode.tagName).toBe('CODE');
    expect(nextCode.className).toContain('break-all');

    const results = screen.getByTestId('preview-results');
    expect(results).toHaveTextContent(xssTag);
    expect(results).toHaveTextContent(longTag);
    expect(results.querySelector('img')).toBeNull();
    expect(window.__otxXss).toBeUndefined();
    expect(within(results).queryAllByRole('link')).toHaveLength(0);
    expect(screen.queryByTestId('ingestion-results')).not.toBeInTheDocument();
    expect(ingestFeedFixture).not.toHaveBeenCalled();

    // Also verify errors <li> branch (invalid_details empty) uses break-all
    previewFeedFixture.mockResolvedValueOnce({
      status: 200,
      data: makeOtxPreviewBody('otx_test_fixture', {
        invalid_details: [],
        errors: [longError],
      }),
    });
    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
    await waitFor(() => expect(screen.getByText(longError).tagName).toBe('LI'));
    expect(screen.getByText(longError).className).toContain('break-all');
  });

  it('switches cleanly between OTX and ThreatFox, CISA KEV, URLhaus preserving non-OTX behaviour', async () => {
    previewFeedFixture.mockImplementation((slug, payload) => {
      if (slug === 'alienvault-otx') {
        return Promise.resolve({
          status: 200,
          data: makeOtxPreviewBody(payload.fixture || 'otx_test_fixture'),
        });
      }
      if (slug === 'threatfox') {
        return Promise.resolve({ status: 200, data: makePreviewBody() });
      }
      if (slug === 'cisa-kev') {
        return Promise.resolve({ status: 200, data: makeRealCisaPreviewBody() });
      }
      if (slug === 'urlhaus') {
        return Promise.resolve({ status: 200, data: makeRealUrlhausPreviewBody() });
      }
      return Promise.reject(new Error(`Unexpected slug ${slug}`));
    });

    renderPage();
    // Initial default ThreatFox preview renders unchanged non-OTX DOM/labels
    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
    await screen.findByText('ThreatFox ID');
    expect(screen.getByText('Query status').parentElement).toHaveTextContent('ok');
    expect(screen.queryByText('Preview status')).not.toBeInTheDocument();
    expect(screen.queryByLabelText('OTX pagination metadata')).not.toBeInTheDocument();
    expect(screen.getByText('ThreatFox ID: 900001')).toBeInTheDocument();
    expect(previewFeedFixture).toHaveBeenLastCalledWith('threatfox', {
      mode: 'fixture',
      fixture: 'threatfox_test_fixture',
    });

    async function switchAndPreview(slug, expectedFixture, readyText) {
      fireEvent.change(screen.getByLabelText('Feed source'), { target: { value: slug } });
      expect(screen.getByLabelText('Fictional fixture')).toHaveValue(expectedFixture);
      // Switching source resets stale preview state immediately
      expect(screen.queryByTestId('preview-results')).not.toBeInTheDocument();
      fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
      await screen.findByText(readyText);
    }

    // OTX
    await switchAndPreview('alienvault-otx', 'otx_test_fixture', 'Parsed (OTX results page)');
    expect(previewFeedFixture).toHaveBeenLastCalledWith('alienvault-otx', {
      mode: 'fixture',
      fixture: 'otx_test_fixture',
    });
    expect(screen.queryByText('Query status')).not.toBeInTheDocument();
    expect(screen.queryByText('ThreatFox ID')).not.toBeInTheDocument();
    expect(screen.queryByText(/ThreatFox ID:/)).not.toBeInTheDocument();
    expect(screen.getByLabelText('OTX pagination metadata')).toBeInTheDocument();
    expect(screen.getByText('OTX ID: 710001')).toBeInTheDocument();

    // CISA KEV (real non-OTX body has no query_status -> existing amber fallback label preserved)
    await switchAndPreview('cisa-kev', 'cisa_kev_test_fixture', '(cisa-kev)');
    expect(previewFeedFixture).toHaveBeenLastCalledWith('cisa-kev', {
      mode: 'fixture',
      fixture: 'cisa_kev_test_fixture',
    });
    expect(screen.getByText('Query status').parentElement).toHaveTextContent(
      'not executed / rejected'
    );
    expect(screen.queryByText('Preview status')).not.toBeInTheDocument();
    expect(screen.queryByLabelText('OTX pagination metadata')).not.toBeInTheDocument();
    expect(screen.queryByText(/OTX ID:/)).not.toBeInTheDocument();
    expect(within(statCardValue('Valid records')).getByText('3')).toBeInTheDocument();

    // URLhaus (real non-OTX body with query_status='ok')
    await switchAndPreview('urlhaus', 'urlhaus_test_fixture', '(urlhaus)');
    expect(previewFeedFixture).toHaveBeenLastCalledWith('urlhaus', {
      mode: 'fixture',
      fixture: 'urlhaus_test_fixture',
    });
    expect(screen.getByText('Query status').parentElement).toHaveTextContent('ok');
    expect(screen.queryByText('Preview status')).not.toBeInTheDocument();
    expect(screen.queryByLabelText('OTX pagination metadata')).not.toBeInTheDocument();
    expect(screen.queryByText(/OTX ID:/)).not.toBeInTheDocument();

    // Back to ThreatFox and then OTX again
    await switchAndPreview('threatfox', 'threatfox_test_fixture', 'ThreatFox ID: 900001');
    expect(previewFeedFixture).toHaveBeenLastCalledWith('threatfox', {
      mode: 'fixture',
      fixture: 'threatfox_test_fixture',
    });
    expect(screen.queryByText(/OTX ID:/)).not.toBeInTheDocument();
    expect(screen.queryByLabelText('OTX pagination metadata')).not.toBeInTheDocument();

    await switchAndPreview('alienvault-otx', 'otx_test_fixture', 'Parsed (OTX results page)');
    expect(previewFeedFixture).toHaveBeenLastCalledWith('alienvault-otx', {
      mode: 'fixture',
      fixture: 'otx_test_fixture',
    });
    expect(screen.getByRole('button', { name: /ingest fixture/i })).toBeEnabled();
    expect(ingestFeedFixture).not.toHaveBeenCalled();
  });

  it('clears OTX request errors when switching sources and keeps OTX ingest fixture-only', async () => {
    previewFeedFixture.mockRejectedValueOnce({ message: 'Network Error' });
    renderPage();
    await selectOtxSource();
    fireEvent.click(screen.getByRole('button', { name: /preview fixture/i }));
    await screen.findByRole('alert');

    fireEvent.change(screen.getByLabelText('Feed source'), { target: { value: 'threatfox' } });
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    expect(screen.getByText('No preview loaded yet')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /ingest fixture/i })).toBeEnabled();

    fireEvent.change(screen.getByLabelText('Feed source'), { target: { value: 'alienvault-otx' } });
    expect(screen.getByRole('button', { name: /ingest fixture/i })).toBeEnabled();
    expect(screen.queryByRole('button', { name: /live/i })).not.toBeInTheDocument();
    expect(ingestFeedFixture).not.toHaveBeenCalled();
  });
  it('runs OTX fixture ingestion as staff-only fixture call with confirmation and simulated warning', async () => {
    const otxIngestBody = {
      ...makeIngestionBody(),
      source: 'alienvault-otx',
      source_name: 'AlienVault OTX',
      source_identifier: 'alienvault-otx',
      fixture: 'otx_test_fixture',
      summary: { ...makeIngestionBody().summary, total_source_records: 12, records_fetched: 9, expired_records: 0 },
      expired_records: 0,
      expired_count: 0,
      expiry_note: 'OTX fixture expiry is not evaluated because the current OTX fixture contract does not provide expiry metadata (expired_records is always 0).',
      warnings: ['OTX fixture expiry is not evaluated because the current OTX fixture contract does not provide expiry metadata (expired_records is always 0).'],
    };
    ingestFeedFixture.mockResolvedValueOnce({ status: 200, data: otxIngestBody });
    renderPage();
    await selectOtxSource();

    expect(screen.getByRole('button', { name: /ingest fixture/i })).toBeEnabled();
    expect(screen.queryByRole('button', { name: /live/i })).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /ingest fixture/i }));
    const dialog = await screen.findByLabelText('Confirm fixture ingestion');
    expect(dialog).toHaveTextContent('Confirm local OTX fixture ingestion');
    expect(dialog).toHaveTextContent('[TEST FIXTURE - NOT A REAL OTX RECORD]');
    expect(dialog).toHaveTextContent('OTX expiry is not evaluated');
    fireEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
    expect(ingestFeedFixture).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole('button', { name: /ingest fixture/i }));
    fireEvent.click(await screen.findByRole('button', { name: /confirm ingestion/i }));
    await waitFor(() => expect(ingestFeedFixture).toHaveBeenCalledTimes(1));
    expect(ingestFeedFixture).toHaveBeenCalledWith('alienvault-otx', { mode: 'fixture', fixture: 'otx_test_fixture' });
    const results = await screen.findByTestId('ingestion-results');
    expect(results).toHaveTextContent('alienvault-otx');
    expect(results).toHaveTextContent('expired 0');
    expect(results).toHaveTextContent('OTX fixture expiry is not evaluated');
  });

  it('shows OTX ingest error safely and never calls live/fetch params', async () => {
    ingestFeedFixture.mockRejectedValueOnce({ response: { status: 403, data: { detail: 'Forbidden' } } });
    renderPage();
    await selectOtxSource();
    fireEvent.click(screen.getByRole('button', { name: /ingest fixture/i }));
    fireEvent.click(await screen.findByRole('button', { name: /confirm ingestion/i }));
    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Permission denied (HTTP 403)');
    expect(ingestFeedFixture).toHaveBeenCalledWith('alienvault-otx', { mode: 'fixture', fixture: 'otx_test_fixture' });
    const body = ingestFeedFixture.mock.calls[0][1];
    expect(body.mode).toBe('fixture');
    expect(body).not.toHaveProperty('url');
    expect(body).not.toHaveProperty('api_key');
  });
});
