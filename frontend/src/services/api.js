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

// Basic response/error interceptor for consistent handling.
api.interceptors.response.use(
  (response) => response,
  (error) => {
    // Expected 4xx responses are surfaced in the UI; avoid console noise.
    const status = error?.response?.status;
    if (!status || status >= 500) {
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

export default api;
