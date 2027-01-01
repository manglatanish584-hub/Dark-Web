import { beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => {
  const requestHandlers = [];
  const responseErrorHandlers = [];
  let createConfig = null;
  const instance = {
    get: vi.fn(),
    post: vi.fn(),
    patch: vi.fn(),
    delete: vi.fn(),
    interceptors: {
      request: { use: vi.fn((handler) => requestHandlers.push(handler)) },
      response: { use: vi.fn((_onFulfilled, onRejected) => responseErrorHandlers.push(onRejected)) },
    },
  };
  return {
    requestHandlers,
    responseErrorHandlers,
    instance,
    getCreateConfig: () => createConfig,
    create: vi.fn((config) => {
      createConfig = config;
      return instance;
    }),
  };
});

vi.mock('axios', () => ({ default: { create: mocks.create } }));

import api, {
  addCaseNote,
  createCase,
  deleteCase,
  deleteReport,
  calculateRiskScore,
  exportReport,
  getActor,
  getCase,
  getCaseActivity,
  getCaseEvidence,
  getCaseNotes,
  getCaseSummary,
  getCsrfCookie,
  getCurrentUser,
  getIndicator,
  getRiskScore,
  getRiskSummary,
  ingestFeedFixture,
  linkCaseEvidence,
  listActors,
  listCaseAssignees,
  listCases,
  listEvidence,
  listFeedSources,
  listIndicators,
  listReports,
  listRiskScores,
  loginUser,
  logoutUser,
  previewFeedFixture,
  setAuthFailureHandler,
  unlinkCaseEvidence,
  updateCase,
} from './api';

const OTX_FIXTURE_IDS_FOR_TEST = [
  'otx_test_fixture',
  'otx_invalid_records_fixture',
  'otx_duplicate_records_fixture',
  'otx_malformed_fixture',
  'otx_pagination_fixture',
];

describe('API utilities', () => {
  beforeEach(() => {
    setAuthFailureHandler(null);
    vi.clearAllMocks();
    Object.defineProperty(document, 'cookie', {
      value: '',
      writable: true,
      configurable: true,
    });
  });

  it('creates a credentials-enabled JSON client', () => {
    expect(api).toBe(mocks.instance);
    expect(mocks.getCreateConfig()).toEqual(
      expect.objectContaining({
        baseURL: expect.stringMatching(/\/api$/),
        withCredentials: true,
        timeout: 15000,
        headers: expect.objectContaining({ 'Content-Type': 'application/json' }),
      })
    );
  });

  it('calls the expected auth and report endpoints', async () => {
    mocks.instance.get.mockResolvedValue({ data: { ok: true } });
    mocks.instance.post.mockResolvedValue({ data: { ok: true } });
    mocks.instance.delete.mockResolvedValue({ data: { ok: true } });

    await getCsrfCookie();
    await getCurrentUser();
    await loginUser('test_user', 'test-password');
    await logoutUser();
    await listReports({ page_size: 5 });
    await deleteReport(7);

    expect(mocks.instance.get).toHaveBeenCalledWith('/auth/csrf/');
    expect(mocks.instance.get).toHaveBeenCalledWith('/auth/me/');
    expect(mocks.instance.get).toHaveBeenCalledWith('/reports/', { params: { page_size: 5 } });
    expect(mocks.instance.post).toHaveBeenCalledWith('/auth/login/', {
      username: 'test_user',
      password: 'test-password',
    });
    expect(mocks.instance.post).toHaveBeenCalledWith('/auth/logout/');
    expect(mocks.instance.delete).toHaveBeenCalledWith('/reports/7/');
  });

  it('calls the expected investigation case endpoints', async () => {
    mocks.instance.get.mockResolvedValue({ data: { results: [] } });
    mocks.instance.post.mockResolvedValue({ data: { id: 1 } });
    mocks.instance.patch.mockResolvedValue({ data: { id: 1 } });
    mocks.instance.delete.mockResolvedValue({ status: 204 });

    await getCaseSummary();
    await listCaseAssignees();
    await listCases({ status: 'open', page: 2 });
    await getCase(1);
    await createCase({ title: 'Fictional Case' });
    await updateCase(1, { status: 'in_progress' });
    await deleteCase(1);
    await getCaseNotes(1);
    await addCaseNote(1, { note: 'Fictional note' });
    await getCaseEvidence(1);
    await linkCaseEvidence(1, { evidence: 5 });
    await unlinkCaseEvidence(1, 5);
    await getCaseActivity(1);
    await listEvidence({ page_size: 20 });

    expect(mocks.instance.get).toHaveBeenCalledWith('/cases/summary/');
    expect(mocks.instance.get).toHaveBeenCalledWith('/cases/assignees/');
    expect(mocks.instance.get).toHaveBeenCalledWith('/cases/', {
      params: { status: 'open', page: 2 },
    });
    expect(mocks.instance.get).toHaveBeenCalledWith('/cases/1/');
    expect(mocks.instance.get).toHaveBeenCalledWith('/cases/1/notes/', { params: {} });
    expect(mocks.instance.get).toHaveBeenCalledWith('/cases/1/evidence/', { params: {} });
    expect(mocks.instance.get).toHaveBeenCalledWith('/cases/1/activity/', { params: {} });
    expect(mocks.instance.get).toHaveBeenCalledWith('/intelligence/evidence/', {
      params: { page_size: 20 },
    });
    expect(mocks.instance.post).toHaveBeenCalledWith('/cases/', { title: 'Fictional Case' });
    expect(mocks.instance.patch).toHaveBeenCalledWith('/cases/1/', { status: 'in_progress' });
    expect(mocks.instance.delete).toHaveBeenCalledWith('/cases/1/');
    expect(mocks.instance.post).toHaveBeenCalledWith('/cases/1/notes/', { note: 'Fictional note' });
    expect(mocks.instance.post).toHaveBeenCalledWith('/cases/1/evidence/', { evidence: 5 });
    expect(mocks.instance.delete).toHaveBeenCalledWith('/cases/1/evidence/5/');
  });

  it('calls the expected risk assessment and live record endpoints', async () => {
    mocks.instance.get.mockResolvedValue({ data: { results: [] } });
    mocks.instance.post.mockResolvedValue({ data: { id: 11, overall_score: 50 } });

    await getRiskSummary();
    await listRiskScores({ category: 'high', include_history: true });
    await getRiskScore(11);
    await calculateRiskScore({ entity_type: 'actor', entity_id: 3 });
    await listActors({ page_size: 100 });
    await getActor(3);
    await listIndicators({ page_size: 100 });
    await getIndicator(4);

    expect(mocks.instance.get).toHaveBeenCalledWith('/analysis/risk-scores/summary/');
    expect(mocks.instance.get).toHaveBeenCalledWith('/analysis/risk-scores/', {
      params: { category: 'high', include_history: true },
    });
    expect(mocks.instance.get).toHaveBeenCalledWith('/analysis/risk-scores/11/');
    expect(mocks.instance.post).toHaveBeenCalledWith('/analysis/risk-scores/calculate/', {
      entity_type: 'actor',
      entity_id: 3,
    });
    expect(mocks.instance.get).toHaveBeenCalledWith('/actors/', { params: { page_size: 100 } });
    expect(mocks.instance.get).toHaveBeenCalledWith('/actors/3/');
    expect(mocks.instance.get).toHaveBeenCalledWith('/intelligence/indicators/', {
      params: { page_size: 100 },
    });
    expect(mocks.instance.get).toHaveBeenCalledWith('/intelligence/indicators/4/');
  });

  it('requests a blob response for JSON report export', async () => {
    const blob = new Blob(['{"id":101,"title":"Fictional Snapshot"}'], {
      type: 'application/json',
    });
    const response = {
      data: blob,
      headers: { 'content-disposition': 'attachment; filename="fictional-snapshot-101.json"' },
    };
    mocks.instance.get.mockResolvedValue(response);

    const result = await exportReport(101);
    expect(mocks.instance.get).toHaveBeenCalledWith('/reports/101/export/', {
      responseType: 'blob',
    });
    expect(result).toBe(response);
    expect(result.data).toBeInstanceOf(Blob);
    expect(await result.data.text()).toContain('Fictional Snapshot');
  });

  it('attaches X-CSRFToken on unsafe methods only', () => {
    document.cookie = 'csrftoken=test-csrf-token';
    const requestInterceptor = mocks.requestHandlers[0];
    expect(typeof requestInterceptor).toBe('function');

    const getConfig = requestInterceptor({ method: 'get', headers: {} });
    expect(getConfig.headers['X-CSRFToken']).toBeUndefined();

    const postConfig = requestInterceptor({ method: 'post', headers: {} });
    expect(postConfig.headers['X-CSRFToken']).toBe('test-csrf-token');

    const deleteConfig = requestInterceptor({ method: 'delete', headers: {} });
    expect(deleteConfig.headers['X-CSRFToken']).toBe('test-csrf-token');
  });

  it('invokes the auth failure handler on 401/403 for non-auth endpoints', async () => {
    const handler = vi.fn();
    setAuthFailureHandler(handler);
    const responseInterceptor = mocks.responseErrorHandlers[0];
    const error = { response: { status: 403 }, config: { url: '/reports/' } };

    await expect(responseInterceptor(error)).rejects.toBe(error);
    expect(handler).toHaveBeenCalledTimes(1);
  });

  it('does not invoke the auth failure handler for auth endpoints or other statuses', async () => {
    const handler = vi.fn();
    setAuthFailureHandler(handler);
    const responseInterceptor = mocks.responseErrorHandlers[0];

    const authError = { response: { status: 400 }, config: { url: '/auth/login/' } };
    await expect(responseInterceptor(authError)).rejects.toBe(authError);
    expect(handler).not.toHaveBeenCalled();

    const forbiddenAuth = { response: { status: 403 }, config: { url: '/auth/logout/' } };
    await expect(responseInterceptor(forbiddenAuth)).rejects.toBe(forbiddenAuth);
    expect(handler).not.toHaveBeenCalled();
  });

  it('calls staff feed sources and hard-allowlists fixture-only preview payloads', async () => {
    mocks.instance.get.mockResolvedValue({ data: { results: [] } });
    mocks.instance.post.mockResolvedValue({ data: { valid: true } });

    await listFeedSources({ page_size: 100 });
    expect(mocks.instance.get).toHaveBeenCalledWith('/feeds/sources/', {
      params: { page_size: 100 },
    });

    await previewFeedFixture('threatfox', {
      mode: 'live',
      fixture: 'threatfox_test_fixture',
      max_records: 5,
      url: 'https://evil.invalid',
      headers: { 'Auth-Key': 'secret' },
      auth_key: 'secret',
    });
    expect(mocks.instance.post).toHaveBeenCalledWith(
      '/feeds/sources/threatfox/preview/',
      { mode: 'fixture', fixture: 'threatfox_test_fixture', max_records: 5 }
    );

    await previewFeedFixture('threatfox', {});
    expect(mocks.instance.post).toHaveBeenLastCalledWith(
      '/feeds/sources/threatfox/preview/',
      { mode: 'fixture' }
    );

    await previewFeedFixture('threatfox/../../admin', { fixture: 'threatfox_expired_fixture' });
    expect(mocks.instance.post).toHaveBeenLastCalledWith(
      '/feeds/sources/threatfox%2F..%2F..%2Fadmin/preview/',
      { mode: 'fixture', fixture: 'threatfox_expired_fixture' }
    );
  });

  it('hard-allowlists ThreatFox fixture ingestion payloads and encodes slug path segment', async () => {
    mocks.instance.post.mockResolvedValue({ data: { valid: true, created: 5 } });

    await ingestFeedFixture('threatfox', {
      mode: 'live',
      fixture: 'threatfox_test_fixture',
      max_records: 3,
      url: 'https://threatfox-api.abuse.ch/api/v1/',
      headers: { 'Auth-Key': 'secret' },
      auth_key: 'secret',
      api_key: 'secret',
      enabled: true,
      source: 'cisa-kev',
      slug: 'urlhaus',
      provenance_url: 'https://evil.invalid/',
    });
    expect(mocks.instance.post).toHaveBeenCalledWith(
      '/feeds/sources/threatfox/ingest-fixture/',
      { mode: 'fixture', fixture: 'threatfox_test_fixture', max_records: 3 }
    );

    await ingestFeedFixture('threatfox', { mode: 'live', url: 'https://evil.invalid' });
    expect(mocks.instance.post).toHaveBeenLastCalledWith(
      '/feeds/sources/threatfox/ingest-fixture/',
      { mode: 'fixture' }
    );

    await ingestFeedFixture('threatfox', { fixture: '', max_records: null });
    expect(mocks.instance.post).toHaveBeenLastCalledWith(
      '/feeds/sources/threatfox/ingest-fixture/',
      { mode: 'fixture' }
    );

    await ingestFeedFixture('threatfox/../../admin', {
      fixture: 'threatfox_invalid_records_fixture',
      max_records: 10,
    });
    expect(mocks.instance.post).toHaveBeenLastCalledWith(
      '/feeds/sources/threatfox%2F..%2F..%2Fadmin/ingest-fixture/',
      { mode: 'fixture', fixture: 'threatfox_invalid_records_fixture', max_records: 10 }
    );
  });

  it('hard-allowlists AlienVault OTX preview payloads and never forwards live mode, URLs, or API keys', async () => {
    mocks.instance.post.mockResolvedValue({ data: { valid: true, fixture: 'otx_pagination_fixture' } });

    await previewFeedFixture('alienvault-otx', {
      mode: 'live',
      fixture: 'otx_pagination_fixture',
      max_records: 4,
      url: 'https://otx.alienvault.com/api/v1/pulses/',
      base_url: 'https://evil.invalid',
      api_key: 'super-secret-otx-key',
      otx_api_key: 'super-secret-otx-key',
      headers: { 'X-OTX-API-KEY': 'super-secret-otx-key' },
      auth_key: 'super-secret-otx-key',
      enabled: true,
      source: 'threatfox',
    });
    expect(mocks.instance.post).toHaveBeenCalledTimes(1);
    expect(mocks.instance.post).toHaveBeenLastCalledWith(
      '/feeds/sources/alienvault-otx/preview/',
      { mode: 'fixture', fixture: 'otx_pagination_fixture', max_records: 4 }
    );

    for (const fixture of OTX_FIXTURE_IDS_FOR_TEST) {
      mocks.instance.post.mockClear();
      await previewFeedFixture('alienvault-otx', { mode: 'live', fixture });
      expect(mocks.instance.post).toHaveBeenCalledWith('/feeds/sources/alienvault-otx/preview/', {
        mode: 'fixture',
        fixture,
      });
    }

    await previewFeedFixture('alienvault-otx', {
      fixture: '',
      max_records: null,
      api_key: 'secret',
    });
    expect(mocks.instance.post).toHaveBeenLastCalledWith('/feeds/sources/alienvault-otx/preview/', {
      mode: 'fixture',
    });

    await previewFeedFixture('alienvault-otx', { fixture: 12345, max_records: '' });
    expect(mocks.instance.post).toHaveBeenLastCalledWith('/feeds/sources/alienvault-otx/preview/', {
      mode: 'fixture',
    });

    await previewFeedFixture('alienvault-otx/../../admin', { fixture: 'otx_test_fixture' });
    expect(mocks.instance.post).toHaveBeenLastCalledWith(
      '/feeds/sources/alienvault-otx%2F..%2F..%2Fadmin/preview/',
      { mode: 'fixture', fixture: 'otx_test_fixture' }
    );
  });
});


