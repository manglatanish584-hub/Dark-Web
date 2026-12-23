import { Users, Database, Radar, AlertTriangle } from 'lucide-react';
import StatCard from '../components/common/StatCard';
import ThreatTrendChart from '../components/dashboard/ThreatTrendChart';
import RecentIndicators from '../components/dashboard/RecentIndicators';
import RelationshipGraph from '../components/graph/RelationshipGraph';
import { stats, threatTrend, intelligenceRecords } from '../utils/constants';

const icons = [Users, Database, Radar, AlertTriangle];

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
          <ThreatTrendChart data={threatTrend} />
        </div>
        <div className="glass-card p-5">
          <h2 className="section-title">Platform Status</h2>
          <p className="mt-1 text-sm text-slate-400">Initial setup overview.</p>
          <div className="mt-5 space-y-4 text-sm">
            <div className="flex items-center justify-between border-b border-slate-700/40 pb-3">
              <span className="text-slate-400">Backend API</span>
              <span className="text-amber-300">Not connected (local setup)</span>
            </div>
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

      <section className="grid gap-6 xl:grid-cols-2">
        <RecentIndicators items={intelligenceRecords} />
        <RelationshipGraph height={360} />
      </section>
    </div>
  );
}
