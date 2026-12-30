import { useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import Sidebar from './Sidebar';
import Topbar from './Topbar';

const pageMeta = {
  '/': {
    title: 'Dashboard',
    subtitle: 'Overview of threat actor intelligence and activity signals.',
  },
  '/actors': {
    title: 'Threat Actors',
    subtitle: 'Review fictional/simulated threat actor profiles and linked records.',
  },
  '/intelligence': {
    title: 'Intelligence',
    subtitle: 'Browse indicators and intelligence records from public sources.',
  },
  '/graph': {
    title: 'Relationship Graph',
    subtitle: 'Visualize relationships between actors, indicators, and campaigns.',
  },
  '/analysis': {
    title: 'AI Analysis',
    subtitle: 'Explainable TF-IDF similarity suggestions for analyst review.',
  },
  '/risk-assessment': {
    title: 'Risk Assessment',
    subtitle: 'Explainable analytical risk estimates for analyst prioritization.',
  },
  '/cases': {
    title: 'Investigations',
    subtitle: 'Manage fictional/simulated investigation cases and analyst notes.',
  },
  '/reports': {
    title: 'Reports',
    subtitle: 'Generate and review intelligence summaries.',
  },
  '/notifications': {
    title: 'Notifications',
    subtitle: 'Review real-time alerts and investigation updates.',
  },
  '/feeds': {
    title: 'Feed Management',
    subtitle: 'Staff-only fixture preview and validation (no live fetch, no database writes).',
  },
  '/settings': {
    title: 'Settings',
    subtitle: 'Configure environment and platform preferences.',
  },
};

export default function Layout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const location = useLocation();
  const meta =
    pageMeta[location.pathname] ||
    (location.pathname.startsWith('/cases/')
      ? { title: 'Investigation Details', subtitle: 'Case information, evidence, notes, and activity.' }
      : location.pathname.startsWith('/actors/')
        ? { title: 'Threat Actor Details', subtitle: 'Record details and explainable risk assessment.' }
        : location.pathname.startsWith('/intelligence/')
          ? { title: 'Indicator Details', subtitle: 'Indicator details and explainable risk assessment.' }
          : { title: 'DWTIS', subtitle: '' });

  return (
    <div className="min-h-screen bg-navy-950 text-slate-100 lg:flex">
      <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar
          title={meta.title}
          subtitle={meta.subtitle}
          onMenuClick={() => setSidebarOpen(true)}
        />
        <main className="flex-1 px-4 py-6 sm:px-6 lg:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
