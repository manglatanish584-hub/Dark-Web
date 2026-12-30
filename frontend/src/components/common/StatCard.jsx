export default function StatCard({ title, value, change, icon: Icon, tone = 'cyan' }) {
  const toneMap = {
    cyan: 'text-cyan-300 bg-cyan-400/10 ring-cyan-400/20',
    blue: 'text-blue-300 bg-blue-400/10 ring-blue-400/20',
    amber: 'text-amber-300 bg-amber-400/10 ring-amber-400/20',
    rose: 'text-rose-300 bg-rose-400/10 ring-rose-400/20',
  };

  return (
    <div className="glass-card p-5">
      <div className="flex items-start justify-between gap-4">
        <div>
          <p className="text-sm text-slate-400">{title}</p>
          <p className="mt-2 text-2xl font-semibold text-slate-100">{value}</p>
          {change && <p className="mt-2 text-xs text-slate-400">{change}</p>}
        </div>
        {Icon && (
          <div className={`rounded-lg p-2.5 ring-1 ${toneMap[tone] || toneMap.cyan}`}>
            <Icon size={20} />
          </div>
        )}
      </div>
    </div>
  );
}
