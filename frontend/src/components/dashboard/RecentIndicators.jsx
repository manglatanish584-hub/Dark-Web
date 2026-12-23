import Badge from '../common/Badge';

export default function RecentIndicators({ items }) {
  return (
    <div className="glass-card p-5">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="section-title">Recent Indicators</h2>
          <p className="mt-1 text-sm text-slate-400">Latest sample records from public/simulated sources.</p>
        </div>
      </div>
      <div className="overflow-x-auto">
        <table className="min-w-full text-left text-sm">
          <thead>
            <tr className="border-b border-slate-700/60 text-slate-400">
              <th className="px-3 py-3 font-medium">ID</th>
              <th className="px-3 py-3 font-medium">Indicator</th>
              <th className="px-3 py-3 font-medium">Type</th>
              <th className="px-3 py-3 font-medium">Confidence</th>
              <th className="px-3 py-3 font-medium">Reported</th>
            </tr>
          </thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.id} className="border-b border-slate-800/80 text-slate-200">
                <td className="px-3 py-3 font-mono text-xs text-cyan-300">{item.id}</td>
                <td className="px-3 py-3 max-w-[240px] truncate text-slate-200" title={item.indicator}>
                  {item.indicator}
                </td>
                <td className="px-3 py-3 text-slate-300">{item.type}</td>
                <td className="px-3 py-3">
                  <Badge value={item.confidence} />
                </td>
                <td className="px-3 py-3 text-slate-400">{item.reported}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
