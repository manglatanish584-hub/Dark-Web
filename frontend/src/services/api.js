import axios from 'axios';

function getCookie(name) {
  if (typeof document === 'undefined') return null;
  const match = document.cookie
    .split('; ')
    .find((row) => row.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.split('=').slice(1).join('=')) : null;
}

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api',
  headers: {
    'Content-Type': 'application/json',
  },
  withCredentials: true,
  timeout: 15000,
});

// Django SessionAuthentication requires the CSRF token on unsafe methods.
api.interceptors.request.use((config) => {
  const method = (config.method || 'get').toLowerCase();
  if (!['get', 'head', 'options'].includes(method)) {
    const csrfToken = getCookie('csrftoken');
    if (csrfToken) {
      config.headers['X-CSRFToken'] = csrfToken;
    }
  }
  return config;
});

// Allows AuthContext to verify whether a 401/403 reflects an expired session.
let authFailureHandler = null;
export const setAuthFailureHandler = (handler) => {
  authFailureHandler = handler;
};

const AUTH_PATHS = ['/auth/'];

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error?.response?.status;
    const url = error?.config?.url || '';
    const isAuthEndpoint = AUTH_PATHS.some((path) => url.includes(path));
    if (status === 401 || status === 403) {
      if (!isAuthEndpoint && typeof authFailureHandler === 'function') {
        Promise.resolve(authFailureHandler()).catch(() => {});
      }
    } else if (!status || status >= 500) {
      console.error('API error:', error?.response?.data || error.message);
    }
    return Promise.reject(error);
  }
);

// Calls GET /api/health/ (baseURL + /health/).
export const healthCheck = () => api.get('/health/');

// Day 4 live graph & timeline endpoints (plain JSON, no pagination envelope).
export const getRelationshipGraph = (params = {}) =>
  api.get('/relationships/graph/', { params });

export const getActivityTimeline = (params = {}) =>
  api.get('/intelligence/timeline/', { params });

// Day 5 reports module (session-authenticated; staff required for writes).
export const generateReport = (payload) =>
  api.post('/reports/generate/', payload);

export const listReports = (params = {}) =>
  api.get('/reports/', { params });

export const getReport = (id) =>
  api.get(`/reports/${id}/`);

export const exportReport = (id) =>
  api.get(`/reports/${id}/export/`, { responseType: 'blob' });

export const deleteReport = (id) =>
  api.delete(`/reports/${id}/`);

// Day 6 session-based authentication (no JWT, no localStorage credentials).
export const getCsrfCookie = () => api.get('/auth/csrf/');
export const getCurrentUser = () => api.get('/auth/me/');
export const loginUser = (username, password) =>
  api.post('/auth/login/', { username, password });
export const logoutUser = () => api.post('/auth/logout/');

// Investigation case management (session-authenticated).
export const getCaseSummary = () => api.get('/cases/summary/');
export const listCaseAssignees = () => api.get('/cases/assignees/');
export const listCases = (params = {}) => api.get('/cases/', { params });
export const getCase = (id) => api.get(`/cases/${id}/`);
export const createCase = (payload) => api.post('/cases/', payload);
export const updateCase = (id, payload) => api.patch(`/cases/${id}/`, payload);
export const deleteCase = (id) => api.delete(`/cases/${id}/`);

export const getCaseNotes = (id, params = {}) =>
  api.get(`/cases/${id}/notes/`, { params });
export const addCaseNote = (id, payload) =>
  api.post(`/cases/${id}/notes/`, payload);

export const getCaseEvidence = (id, params = {}) =>
  api.get(`/cases/${id}/evidence/`, { params });
export const linkCaseEvidence = (id, payload) =>
  api.post(`/cases/${id}/evidence/`, payload);
export const unlinkCaseEvidence = (id, evidenceId) =>
  api.delete(`/cases/${id}/evidence/${evidenceId}/`);

export const getCaseActivity = (id, params = {}) =>
  api.get(`/cases/${id}/activity/`, { params });

// Existing simulated/public evidence library used when linking to a case.
export const listEvidence = (params = {}) =>
  api.get('/intelligence/evidence/', { params });

// Live public/simulated intelligence records used for detail views and risk selection.
export const listActors = (params = {}) => api.get('/actors/', { params });
export const getActor = (id) => api.get(`/actors/${id}/`);
export const listIndicators = (params = {}) =>
  api.get('/intelligence/indicators/', { params });
export const getIndicator = (id) => api.get(`/intelligence/indicators/${id}/`);

// Explainable threat risk scoring (analytical estimates only).
export const getRiskSummary = () => api.get('/analysis/risk-scores/summary/');
export const listRiskScores = (params = {}) =>
  api.get('/analysis/risk-scores/', { params });
export const getRiskScore = (id) => api.get(`/analysis/risk-scores/${id}/`);
export const calculateRiskScore = (payload) =>
  api.post('/analysis/risk-scores/calculate/', payload);

// AI/ML similarity analysis (defensive, explainable, review-required).
export const getSimilarities = (params = {}) =>
  api.get('/analysis/similarities/', { params });

// Relationships / activities for detail views.
export const listRelationships = (params = {}) =>
  api.get('/relationships/', { params });
export const listActivities = (params = {}) =>
  api.get('/intelligence/activities/', { params });

// Notifications (per-user, session-authenticated).
export const listNotifications = (params = {}) => api.get('/notifications/', { params });
export const listUnreadNotifications = (params = {}) => api.get('/notifications/unread/', { params });
export const getUnreadNotificationCount = () => api.get('/notifications/unread-count/');
export const getNotification = (id) => api.get(`/notifications/${id}/`);
export const markNotificationRead = (id) => api.post(`/notifications/${id}/read/`);
export const markAllNotificationsRead = () => api.post('/notifications/read-all/');
export const deleteNotification = (id) => api.delete(`/notifications/${id}/`);

// Staff-only feed management: read source definitions and run local fixture previews.
// Hard-allowlisted to fixture mode + fixture/max_records only; clients can never
// pass URLs, headers, auth keys, or mode='live' through this helper.
export const listFeedSources = (params = {}) =>
  api.get('/feeds/sources/', { params });

export const previewFeedFixture = (slug, payload = {}) => {
  const body = { mode: 'fixture' };
  if (payload && typeof payload === 'object') {
    if (typeof payload.fixture === 'string' && payload.fixture) {
      body.fixture = payload.fixture;
    }
    if (
      payload.max_records !== undefined &&
      payload.max_records !== null &&
      payload.max_records !== ''
    ) {
      body.max_records = payload.max_records;
    }
  }
  return api.post(
    `/feeds/sources/${encodeURIComponent(slug)}/preview/`,
    body
  );
};

// Staff-only ThreatFox fixture-only ingestion: hard-allowlisted to fixture mode +
// fixture/max_records only. Never forwards URLs, keys, headers, or mode='live'.
export const ingestFeedFixture = (slug, payload = {}) => {
  const body = { mode: 'fixture' };
  if (payload && typeof payload === 'object') {
    if (typeof payload.fixture === 'string' && payload.fixture) {
      body.fixture = payload.fixture;
    }
    if (
      payload.max_records !== undefined &&
      payload.max_records !== null &&
      payload.max_records !== ''
    ) {
      body.max_records = payload.max_records;
    }
  }
  return api.post(
    `/feeds/sources/${encodeURIComponent(slug)}/ingest-fixture/`,
    body
  );
};

export default api;
