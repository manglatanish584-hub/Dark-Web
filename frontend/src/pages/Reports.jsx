import { reports } from '../utils/constants';

const statusStyles = {
  Draft: 'text-amber-300',
  Ready: 'text-emerald-300',
};

export default function Reports() {
  return (
    <div className="space-y-6">
      <div className="glass-card p-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h2 className="section-title">Reports</h2>
            <p className="mt-1 text-sm text-slate-400">
              Placeholder report list. Report generation will be connected in a later phase.
            </p>
          </div>
          <button
            type="button"
            className="inline-flex items-center justify-center rounded-lg bg-cyan-500/15 px-4 py-2 text-sm font-medium text-cyan-300 ring-1 ring-cyan-400/30 hover:bg-cyan-500/20"
          >
            New Report (placeholder)
          </button>
        </div>

        <div className="mt-5 overflow-x-auto">
          <table className="min-w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-700/60 text-slate-400">
                <th className="px-3 py-3 font-medium">ID</th>
                <th className="px-3 py-3 font-medium">Name</th>
                <th className="px-3 py-3 font-medium">Date</th>
                <th className="px-3 py-3 font-medium">Owner</th>
                <th className="px-3 py-3 font-medium">Status</th>
              </tr>
            </thead>
            <tbody>
              {reports.map((report) => (
                <tr key={report.id} className="border-b border-slate-800/80">
                  <td className="px-3 py-3 font-mono text-xs text-cyan-300">{report.id}</td>
                  <td className="px-3 py-3 text-slate-100">{report.name}</td>
                  <td className="px-3 py-3 text-slate-400">{report.date}</td>
                  <td className="px-3 py-3 text-slate-300">{report.owner}</td>
                  <td className={`px-3 py-3 font-medium ${statusStyles[report.status] || 'text-slate-300'}`}>
                    {report.status}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
