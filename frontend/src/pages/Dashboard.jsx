import { lazy, Suspense, useEffect, useState } from 'react';
import { Loader2, Users, Database, Radar, AlertTriangle } from 'lucide-react';
import StatCard from '../components/common/StatCard';
import ApiStatus from '../components/dashboard/ApiStatus';
import RecentIndicators from '../components/dashboard/RecentIndicators';
import RecentReports from '../components/reports/RecentReports';
import RecentInvestigations from '../components/cases/RecentInvestigations';
import RecentRiskAssessments from '../components/risk/RecentRiskAssessments';
import RecentAlerts from '../components/notifications/RecentAlerts';
import { useAuth } from '../context/AuthContext';
import {
  getActivityTimeline,
  getCaseSummary,
  getRiskSummary,
  listActors,
  listIndicators,
} from '../services/api';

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

function buildTrend(events) {
  const byMonth = new Map();
  (events || []).forEach((event) => {
    const month = String(event.date || '').slice(0, 7);
    if (!month) return;
    const row = byMonth.get(month) || { month, indicators: 0, alerts: 0 };
    if (event.event_type?.startsWith('indicator')) row.indicators += 1;
    else row.alerts += 1;
    byMonth.set(month, row);
  });
  return [...byMonth.values()]
    .sort((a, b) => a.month.localeCompare(b.month))
    .slice(-6)
    .map((row) => ({ ...row, month: row.month.slice(5) + '/' + row.month.slice(0, 4) }));
}

export default function Dashboard() {
  const { isAuthenticated } = useAuth();
  const [stats, setStats] = useState([
    { title: 'Threat Actors Tracked', value: '—', change: 'Fictional profiles', tone: 'cyan' },
    { title: 'Indicators Collected', value: '—', change: 'Simulated/public records', tone: 'blue' },
    { title: 'Active Investigations', value: '—', change: 'Open + in progress', tone: 'green' },
    { title: 'High/Critical Risks', value: '—', change: 'Latest assessments', tone: 'amber' },
  ]);
  const [recentIndicators, setRecentIndicators] = useState([]);
  const [indicatorsLoading, setIndicatorsLoading] = useState(true);
  const [trend, setTrend] = useState([]);

  useEffect(() => {
    let mounted = true;
    const load = async () => {
      const results = await Promise.allSettled([
        listActors({ page_size: 1 }),
        isAuthenticated ? getCaseSummary() : Promise.resolve({ data: null }),
        isAuthenticated ? getRiskSummary() : Promise.resolve({ data: null }),
        listIndicators({ page_size: 5 }),
        getActivityTimeline(),
      ]);
      if (!mounted) return;
      const [actorsRes, casesRes, riskRes, recentRes, timelineRes] = results;
      const actorCount = actorsRes.status === 'fulfilled' ? (actorsRes.value.data?.count ?? '—') : '—';
      const indicatorCount = recentRes.status === 'fulfilled' ? (recentRes.value.data?.count ?? '—') : '—';
      const caseSummary = casesRes.status === 'fulfilled' ? casesRes.value.data : null;
      const riskSummary = riskRes.status === 'fulfilled' ? riskRes.value.data : null;
      const activeCases = caseSummary ? (Number(caseSummary.open_cases || 0) + Number(caseSummary.in_progress_cases || 0)) : '—';
      const highCritical = riskSummary ? (Number(riskSummary.high || 0) + Number(riskSummary.critical || 0)) : '—';
      setStats([
        { title: 'Threat Actors Tracked', value: String(actorCount), change: 'Fictional profiles', tone: 'cyan' },
        { title: 'Indicators Collected', value: String(indicatorCount), change: 'Simulated/public records', tone: 'blue' },
        { title: 'Active Investigations', value: String(activeCases), change: caseSummary ? `${caseSummary.total_cases || 0} total cases` : 'Sign in to view', tone: 'green' },
        { title: 'High/Critical Risks', value: String(highCritical), change: riskSummary ? `${riskSummary.total_records || 0} assessed records` : 'Sign in to view', tone: 'amber' },
      ]);
      setRecentIndicators(
        recentRes.status === 'fulfilled' ? (recentRes.value.data?.results || []) : []
      );
      setIndicatorsLoading(false);
      setTrend(timelineRes.status === 'fulfilled' ? buildTrend(timelineRes.value.data?.results || []) : []);
    };
    load();
    return () => { mounted = false; };
  }, [isAuthenticated]);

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
            <ThreatTrendChart data={trend} />
          </Suspense>
        </div>
        <div className="glass-card p-5">
          <h2 className="section-title">Platform Status</h2>
          <p className="mt-1 text-sm text-slate-400">Live system overview.</p>
          <div className="mt-5 space-y-4 text-sm">
            <ApiStatus />
            <div className="flex items-center justify-between border-b border-slate-700/40 pb-3">
              <span className="text-slate-400">Data Source</span>
              <span className="text-slate-200">Simulated / Public datasets</span>
            </div>
            <div className="flex items-center justify-between border-b border-slate-700/40 pb-3">
              <span className="text-slate-400">Graph Engine</span>
              <span className="text-cyan-300">Cytoscape.js</span>
            </div>
            <div className="flex items-center justify-between">
              <span className="text-slate-400">AI Module</span>
              <span className="text-slate-300">TF-IDF Similarity (defensive)</span>
            </div>
          </div>
          <div className="mt-6 rounded-lg border border-cyan-400/20 bg-cyan-400/5 p-3 text-xs text-slate-300">
            This dashboard displays fictional/simulated data for defensive cybersecurity research and demo purposes.
          </div>
        </div>
      </section>

      {isAuthenticated && <RecentAlerts />}

      <RecentInvestigations />

      <RecentRiskAssessments />

      <RecentReports />

      <section className="grid gap-6 xl:grid-cols-2">
        <RecentIndicators items={recentIndicators} loading={indicatorsLoading} />
        <Suspense fallback={<GraphFallback height={360} />}>
          <RelationshipGraph height={360} />
        </Suspense>
      </section>
    </div>
  );
}
