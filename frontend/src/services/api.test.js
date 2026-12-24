import { beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => {
  const requestHandlers = [];
  const responseErrorHandlers = [];
  let createConfig = null;
  const instance = {
    get: vi.fn(),
    post: vi.fn(),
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
  deleteReport,
  exportReport,
  getCsrfCookie,
  getCurrentUser,
  listReports,
  loginUser,
  logoutUser,
  setAuthFailureHandler,
} from './api';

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
});
