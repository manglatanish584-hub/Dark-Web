import { Link } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import Badge from '../common/Badge';

export default function RecentIndicators({ items = [], loading = false }) {
  return (
    <div className="glass-card p-5">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="section-title">Recent Indicators</h2>
          <p className="mt-1 text-sm text-slate-400">Latest indicators from the current database.</p>
        </div>
        <Link to="/intelligence" className="text-xs font-medium text-cyan-300 hover:text-cyan-200">View all</Link>
      </div>
      {loading && (
        <div className="flex items-center gap-2 py-8 text-sm text-slate-400">
          <Loader2 size={16} className="animate-spin text-cyan-300" /> Loading indicators...
        </div>
      )}
      {!loading && items.length === 0 && (
        <p className="py-8 text-sm text-slate-500">No indicators recorded yet.</p>
      )}
      {!loading && items.length > 0 && (
        <div className="overflow-x-auto">
          <table className="min-w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-700/60 text-slate-400">
                <th className="px-3 py-3 font-medium">ID</th>
                <th className="px-3 py-3 font-medium">Indicator</th>
                <th className="px-3 py-3 font-medium">Type</th>
                <th className="px-3 py-3 font-medium">Confidence</th>
                <th className="px-3 py-3 font-medium">Last seen</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id} className="border-b border-slate-800/80 text-slate-200">
                  <td className="px-3 py-3 font-mono text-xs text-cyan-300">#{item.id}</td>
                  <td className="max-w-[240px] truncate px-3 py-3 text-slate-200" title={item.value}>
                    <Link to={`/intelligence/${item.id}`} className="hover:text-cyan-200">{item.value}</Link>
                  </td>
                  <td className="px-3 py-3 text-slate-300">{item.indicator_type}</td>
                  <td className="px-3 py-3">
                    <Badge value={item.confidence_level} />
                  </td>
                  <td className="px-3 py-3 text-slate-400">{item.last_seen || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
