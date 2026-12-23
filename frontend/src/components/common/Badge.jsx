const styles = {
  High: 'bg-rose-500/10 text-rose-300 ring-rose-400/20',
  Medium: 'bg-amber-500/10 text-amber-300 ring-amber-400/20',
  Low: 'bg-emerald-500/10 text-emerald-300 ring-emerald-400/20',
  Critical: 'bg-red-500/10 text-red-300 ring-red-400/20',
  Active: 'bg-cyan-500/10 text-cyan-300 ring-cyan-400/20',
  Monitoring: 'bg-blue-500/10 text-blue-300 ring-blue-400/20',
  Dormant: 'bg-slate-500/10 text-slate-300 ring-slate-400/20',
};

export default function Badge({ value }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-1 text-xs font-medium ring-1 ${
        styles[value] || 'bg-slate-500/10 text-slate-300 ring-slate-400/20'
      }`}
    >
      {value}
    </span>
  );
}
