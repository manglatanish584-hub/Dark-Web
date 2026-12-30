import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import ProtectedRoute from '../components/auth/ProtectedRoute';
import { useAuth } from '../context/AuthContext';
import { listFeedSources, previewFeedFixture } from '../services/api';
import FeedManagement from './FeedManagement';

vi.mock('../context/AuthContext', () => ({
  useAuth: vi.fn(),
}));

vi.mock('../services/api', () => ({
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
  });

  it('redirects anonymous users to login via ProtectedRoute and never calls feed APIs', async () => {
    setAuth({ isAuthenticated: false, isStaff: false });
    renderPage();
    expect(await screen.findByText('Login page')).toBeInTheDocument();
    expect(listFeedSources).not.toHaveBeenCalled();
    expect(previewFeedFixture).not.toHaveBeenCalled();
  });

  it('blocks authenticated non-staff users and never calls feed APIs', () => {
    setAuth({ isAuthenticated: true, isStaff: false });
    renderPage();
    expect(screen.getAllByText('Staff access required').length).toBeGreaterThan(0);
    expect(screen.queryByRole('button', { name: /preview fixture/i })).not.toBeInTheDocument();
    expect(listFeedSources).not.toHaveBeenCalled();
    expect(previewFeedFixture).not.toHaveBeenCalled();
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
    expect(screen.getByText(/Fixture-only preview — no live fetch, no ingestion, no writes/i)).toBeInTheDocument();
    expect(screen.getByText('Staff only · Fixture mode')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /preview fixture/i })).toBeEnabled();

    const fixtureSelect = screen.getByLabelText('Fictional fixture');
    expect(within(fixtureSelect).getAllByRole('option')).toHaveLength(4);
    expect(screen.getByLabelText(/Max records bound/)).toBeInTheDocument();

    expect(screen.queryByRole('button', { name: /live/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /fetch/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /sync/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /enable/i })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /ingest/i })).not.toBeInTheDocument();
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
