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
    subtitle: 'Track and review known threat actor profiles (sample data).',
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
    subtitle: 'Planned ML/NLP analysis workspace (future phase).',
  },
  '/reports': {
    title: 'Reports',
    subtitle: 'Generate and review intelligence summaries.',
  },
  '/settings': {
    title: 'Settings',
    subtitle: 'Configure environment and platform preferences.',
  },
};

export default function Layout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const location = useLocation();
  const meta = pageMeta[location.pathname] || { title: 'DWTIS', subtitle: '' };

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
