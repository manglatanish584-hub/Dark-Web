import Badge from '../components/common/Badge';
import ActivityTimeline from '../components/intelligence/ActivityTimeline';
import { intelligenceRecords } from '../utils/constants';

export default function Intelligence() {
  return (
    <div className="space-y-6">
      <div className="glass-card p-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h2 className="section-title">Intelligence Records</h2>
            <p className="mt-1 text-sm text-slate-400">
              Public/simulated indicators for platform scaffolding. No private or illegal-source collection.
            </p>
          </div>
          <div className="text-xs text-slate-400">
            Records: <span className="font-medium text-slate-200">{intelligenceRecords.length}</span>
          </div>
        </div>

        <div className="mt-5 overflow-x-auto">
          <table className="min-w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-700/60 text-slate-400">
                <th className="px-3 py-3 font-medium">ID</th>
                <th className="px-3 py-3 font-medium">Indicator</th>
                <th className="px-3 py-3 font-medium">Type</th>
                <th className="px-3 py-3 font-medium">Source</th>
                <th className="px-3 py-3 font-medium">Confidence</th>
                <th className="px-3 py-3 font-medium">Reported</th>
              </tr>
            </thead>
            <tbody>
              {intelligenceRecords.map((row) => (
                <tr key={row.id} className="border-b border-slate-800/80">
                  <td className="px-3 py-3 font-mono text-xs text-cyan-300">{row.id}</td>
                  <td className="px-3 py-3 max-w-[280px] truncate text-slate-200" title={row.indicator}>{row.indicator}</td>
                  <td className="px-3 py-3 text-slate-300">{row.type}</td>
                  <td className="px-3 py-3 text-slate-400">{row.source}</td>
                  <td className="px-3 py-3"><Badge value={row.confidence} /></td>
                  <td className="px-3 py-3 text-slate-400">{row.reported}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <ActivityTimeline />
    </div>
  );
}
