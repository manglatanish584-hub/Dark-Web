import { useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { healthCheck } from '../../services/api';
import { useFetch } from '../../hooks/useFetch';

/**
 * Shows live connection status for GET /api/health/.
 * Connected only when the API responds with status: "success".
 */
export default function ApiStatus() {
  const [refreshKey, setRefreshKey] = useState(0);
  const { data, loading, error } = useFetch(healthCheck, [refreshKey]);

  const payload = data?.data;
  const connected = !loading && !error && payload?.status === 'success';
  const label = loading ? 'Loading...' : connected ? 'Connected' : 'Disconnected';

  const tone = loading
    ? 'text-cyan-300'
    : connected
      ? 'text-emerald-300'
      : 'text-rose-300';

  const dot = loading
    ? 'bg-cyan-400'
    : connected
      ? 'bg-emerald-400'
      : 'bg-rose-400';

  const detail = loading
    ? 'Checking /api/health/ ...'
    : connected
      ? payload?.message || 'API returned status: success'
      : error?.code === 'ECONNABORTED'
        ? 'Request timed out. Check if the backend is running.'
        : error?.message || 'Unable to reach the backend API.';

  return (
    <div className="border-b border-slate-700/40 pb-3">
      <div className="flex items-center justify-between gap-3">
        <span className="text-slate-400">Backend API</span>
        <div className="flex items-center gap-2">
          <span className={`inline-flex items-center gap-2 font-medium ${tone}`}>
            <span className={`h-2 w-2 rounded-full ${dot}`} />
            {label}
          </span>
          <button
            type="button"
            onClick={() => setRefreshKey((key) => key + 1)}
            disabled={loading}
            className="rounded-md p-1 text-slate-400 hover:bg-navy-700 hover:text-cyan-300 disabled:opacity-40"
            aria-label="Recheck API connection"
            title="Recheck API connection"
          >
            <RefreshCw size={13} />
          </button>
        </div>
      </div>
      <p className="mt-1.5 truncate text-xs text-slate-500" title={detail}>
        {detail}
      </p>
    </div>
  );
}
