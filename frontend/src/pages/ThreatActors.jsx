import Badge from '../components/common/Badge';
import { threatActors } from '../utils/constants';

export default function ThreatActors() {
  return (
    <div className="space-y-6">
      <div className="glass-card p-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h2 className="section-title">Threat Actor Profiles</h2>
            <p className="mt-1 text-sm text-slate-400">
              Sample actor records for structure/demo purposes only. No real-world deanonymization.
            </p>
          </div>
          <div className="text-xs text-slate-400">
            Total: <span className="font-medium text-slate-200">{threatActors.length}</span>
          </div>
        </div>

        <div className="mt-5 overflow-x-auto">
          <table className="min-w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-700/60 text-slate-400">
                <th className="px-3 py-3 font-medium">ID</th>
                <th className="px-3 py-3 font-medium">Alias</th>
                <th className="px-3 py-3 font-medium">Type</th>
                <th className="px-3 py-3 font-medium">Risk</th>
                <th className="px-3 py-3 font-medium">Status</th>
                <th className="px-3 py-3 font-medium">Last Seen</th>
              </tr>
            </thead>
            <tbody>
              {threatActors.map((actor) => (
                <tr key={actor.id} className="border-b border-slate-800/80">
                  <td className="px-3 py-3 font-mono text-xs text-cyan-300">{actor.id}</td>
                  <td className="px-3 py-3 font-medium text-slate-100">{actor.alias}</td>
                  <td className="px-3 py-3 text-slate-300">{actor.type}</td>
                  <td className="px-3 py-3"><Badge value={actor.risk} /></td>
                  <td className="px-3 py-3"><Badge value={actor.status} /></td>
                  <td className="px-3 py-3 text-slate-400">{actor.lastSeen}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
