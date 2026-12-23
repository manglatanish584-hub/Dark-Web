import {
  ResponsiveContainer,
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from 'recharts';

export default function ThreatTrendChart({ data }) {
  return (
    <div className="glass-card p-5">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="section-title">Indicator & Alert Trend</h2>
          <p className="mt-1 text-sm text-slate-400">Sample activity over the last 6 months.</p>
        </div>
        <span className="rounded-md bg-navy-700 px-2.5 py-1 text-xs text-slate-300">Sample</span>
      </div>
      <div className="h-72">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 10, right: 10, left: -10, bottom: 0 }}>
            <defs>
              <linearGradient id="colorIndicators" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#22d3ee" stopOpacity={0.35} />
                <stop offset="95%" stopColor="#22d3ee" stopOpacity={0} />
              </linearGradient>
              <linearGradient id="colorAlerts" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.35} />
                <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" stroke="#1f2f4a" />
            <XAxis dataKey="month" stroke="#94a3b8" tickLine={false} axisLine={false} />
            <YAxis stroke="#94a3b8" tickLine={false} axisLine={false} />
            <Tooltip
              contentStyle={{
                backgroundColor: '#111a2e',
                border: '1px solid rgba(100,116,139,0.4)',
                borderRadius: '0.5rem',
                color: '#e2e8f0',
              }}
            />
            <Legend />
            <Area type="monotone" dataKey="indicators" stroke="#22d3ee" fill="url(#colorIndicators)" strokeWidth={2} />
            <Area type="monotone" dataKey="alerts" stroke="#3b82f6" fill="url(#colorAlerts)" strokeWidth={2} />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
