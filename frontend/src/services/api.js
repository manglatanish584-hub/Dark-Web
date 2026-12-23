import axios from 'axios';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api',
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 10000,
});

// Basic response/error interceptor for consistent handling.
api.interceptors.response.use(
  (response) => response,
  (error) => {
    // In a real app, route this to a notification system.
    console.error('API error:', error?.response?.data || error.message);
    return Promise.reject(error);
  }
);

// Calls GET /api/health/ (baseURL + /health/).
export const healthCheck = () => api.get('/health/');

export default api;
