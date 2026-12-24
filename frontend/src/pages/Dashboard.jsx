import { lazy, Suspense } from 'react';
import { Loader2, Users, Database, Radar, AlertTriangle } from 'lucide-react';
import StatCard from '../components/common/StatCard';
import ApiStatus from '../components/dashboard/ApiStatus';
import RecentIndicators from '../components/dashboard/RecentIndicators';
import RecentReports from '../components/reports/RecentReports';
import { stats, threatTrend, intelligenceRecords } from '../utils/constants';

const ThreatTrendChart = lazy(() => import('../components/dashboard/ThreatTrendChart'));
const RelationshipGraph = lazy(() => import('../components/graph/RelationshipGraph'));

const icons = [Users, Database, Radar, AlertTriangle];

function ChartFallback() {
  return (
    <div className="glass-card flex h-[368px] items-center justify-center gap-2 text-xs text-slate-400">
      <Loader2 size={16} className="animate-spin text-cyan-300" />
      <span>Loading trend chart...</span>
    </div>
  );
}

function GraphFallback({ height }) {
  return (
    <div
      className="glass-card flex items-center justify-center gap-2 text-xs text-slate-400"
      style={{ minHeight: `${height + 100}px` }}
    >
      <Loader2 size={16} className="animate-spin text-cyan-300" />
      <span>Loading relationship graph...</span>
    </div>
  );
}

export default function Dashboard() {
  return (
    <div className="space-y-6">
      <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map((item, index) => (
          <StatCard key={item.title} {...item} icon={icons[index]} />
        ))}
      </section>

      <section className="grid gap-6 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <Suspense fallback={<ChartFallback />}>
            <ThreatTrendChart data={threatTrend} />
          </Suspense>
        </div>
        <div className="glass-card p-5">
          <h2 className="section-title">Platform Status</h2>
          <p className="mt-1 text-sm text-slate-400">Initial setup overview.</p>
          <div className="mt-5 space-y-4 text-sm">
            <ApiStatus />
            <div className="flex items-center justify-between border-b border-slate-700/40 pb-3">
              <span className="text-slate-400">Data Source</span>
              <span className="text-slate-200">Sample / Public datasets</span>
            </div>
            <div className="flex items-center justify-between border-b border-slate-700/40 pb-3">
              <span className="text-slate-400">Graph Engine</span>
              <span className="text-cyan-300">Cytoscape.js ready</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-400">AI Module</span>
              <span className="text-slate-300">Planned (future phase)</span>
            </div>
          </div>
          <div className="mt-6 rounded-lg border border-cyan-400/20 bg-cyan-400/5 p-3 text-xs text-slate-300">
            This dashboard displays fictional sample data for defensive cybersecurity research and UI scaffolding.
          </div>
        </div>
      </section>

      <RecentReports />

      <section className="grid gap-6 xl:grid-cols-2">
        <RecentIndicators items={intelligenceRecords} />
        <Suspense fallback={<GraphFallback height={360} />}>
          <RelationshipGraph height={360} />
        </Suspense>
      </section>
    </div>
  );
}
