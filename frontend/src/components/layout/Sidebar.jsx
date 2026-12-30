import { NavLink } from 'react-router-dom';
import {
  BriefcaseBusiness,
  LayoutDashboard,
  Users,
  Database,
  Network,
  BrainCircuit,
  Gauge,
  FileText,
  Settings,
  Shield,
  Lock,
  X,
  Bell,
  Rss,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';

const navItems = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/actors', label: 'Threat Actors', icon: Users },
  { to: '/intelligence', label: 'Intelligence', icon: Database },
  { to: '/graph', label: 'Relationship Graph', icon: Network },
  { to: '/analysis', label: 'AI Analysis', icon: BrainCircuit },
  { to: '/risk-assessment', label: 'Risk Assessment', icon: Gauge, protected: true },
  { to: '/cases', label: 'Investigations', icon: BriefcaseBusiness, protected: true },
  { to: '/reports', label: 'Reports', icon: FileText, protected: true },
  { to: '/notifications', label: 'Notifications', icon: Bell, protected: true },
  { to: '/feeds', label: 'Feed Management', icon: Rss, protected: true, staffOnly: true },
  { to: '/settings', label: 'Settings', icon: Settings, protected: true, staffOnly: true },
];

export default function Sidebar({ open, onClose }) {
  const { isAuthenticated, isStaff } = useAuth();
  return (
    <>
      {/* Mobile overlay */}
      {open && (
        <button
          aria-label="Close menu"
          className="fixed inset-0 z-30 bg-black/50 lg:hidden"
          onClick={onClose}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 w-72 transform border-r border-slate-700/50 bg-navy-900/95 backdrop-blur transition-transform duration-200 lg:static lg:translate-x-0 ${
          open ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex h-full flex-col">
          <div className="flex items-center justify-between gap-3 border-b border-slate-700/50 px-6 py-5">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-cyan-400/10 text-cyan-400 ring-1 ring-cyan-400/30">
                <Shield size={22} />
              </div>
              <div>
                <p className="text-sm font-semibold tracking-wide text-slate-100">DWTIS</p>
                <p className="text-xs text-slate-400">Threat Intel Platform</p>
              </div>
            </div>
            <button
              className="rounded-md p-2 text-slate-400 hover:bg-navy-700 hover:text-slate-100 lg:hidden"
              onClick={onClose}
              aria-label="Close sidebar"
            >
              <X size={18} />
            </button>
          </div>

          <nav className="flex-1 space-y-1 px-3 py-4">
            {navItems.map(({ to, label, icon: Icon, protected: restricted, staffOnly }) => {
              const locked = restricted && (!isAuthenticated || (staffOnly && !isStaff));
              return (
                <NavLink
                  key={to}
                  to={to}
                  end={to === '/'}
                  onClick={onClose}
                  className={({ isActive }) =>
                    `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                      isActive
                        ? 'bg-cyan-400/10 text-cyan-300 ring-1 ring-cyan-400/20'
                        : 'text-slate-300 hover:bg-navy-700 hover:text-slate-100'
                    }`
                  }
                >
                  <Icon size={18} />
                  <span>{label}</span>
                  {locked && <Lock size={13} className="ml-auto text-slate-500" />}
                </NavLink>
              );
            })}
          </nav>

          <div className="border-t border-slate-700/50 px-5 py-4">
            <p className="text-xs text-slate-500">Defensive research use only.</p>
            <p className="mt-1 text-xs text-slate-600">v0.1.0 • Sample data</p>
          </div>
        </div>
      </aside>
    </>
  );
}
