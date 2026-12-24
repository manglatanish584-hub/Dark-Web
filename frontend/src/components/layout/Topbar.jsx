import { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { Loader2, LogIn, LogOut, Menu, Bell, Search, ShieldCheck } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';

export default function Topbar({ title, subtitle, onMenuClick }) {
  const { user, isAuthenticated, isStaff, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [signingOut, setSigningOut] = useState(false);

  const handleLogout = async () => {
    setSigningOut(true);
    try {
      await logout();
      navigate('/', { replace: true });
    } finally {
      setSigningOut(false);
    }
  };

  const initials = (user?.username || 'G').slice(0, 1).toUpperCase();

  return (
    <header className="sticky top-0 z-20 border-b border-slate-700/50 bg-navy-950/80 backdrop-blur">
      <div className="flex items-center justify-between gap-4 px-4 py-4 sm:px-6 lg:px-8">
        <div className="flex items-center gap-3">
          <button
            className="rounded-md p-2 text-slate-300 hover:bg-navy-700 hover:text-slate-100 lg:hidden"
            onClick={onMenuClick}
            aria-label="Open menu"
          >
            <Menu size={20} />
          </button>
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-slate-100">{title}</h1>
            {subtitle && <p className="mt-0.5 text-sm text-slate-400">{subtitle}</p>}
          </div>
        </div>

        <div className="flex items-center gap-2 sm:gap-3">
          <div className="hidden items-center gap-2 rounded-lg border border-slate-700/60 bg-navy-800/70 px-3 py-2 text-sm text-slate-400 md:flex">
            <Search size={16} />
            <span>Search indicators...</span>
          </div>
          <button
            className="relative rounded-lg border border-slate-700/60 bg-navy-800/70 p-2 text-slate-300 hover:text-cyan-300"
            aria-label="Notifications"
          >
            <Bell size={18} />
            <span className="absolute right-1.5 top-1.5 h-2 w-2 rounded-full bg-cyan-400" />
          </button>

          {isAuthenticated ? (
            <div className="flex items-center gap-2 rounded-lg border border-slate-700/60 bg-navy-800/70 px-2.5 py-1.5">
              <div className="relative flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-cyan-400/30 to-blue-500/30 text-sm font-semibold text-cyan-200 ring-1 ring-cyan-400/30">
                {initials}
                <span className="absolute -bottom-0.5 -right-0.5 h-2.5 w-2.5 rounded-full border-2 border-navy-800 bg-emerald-400" />
              </div>
              <div className="hidden leading-tight sm:block">
                <p className="max-w-[140px] truncate text-xs font-semibold text-slate-100" title={user.username}>
                  {user.username}
                </p>
                <span
                  className={`inline-flex items-center gap-1 text-[10px] font-medium ${
                    isStaff ? 'text-cyan-300' : 'text-slate-400'
                  }`}
                >
                  {isStaff && <ShieldCheck size={10} />}
                  {isStaff ? 'Staff' : 'Analyst'}
                </span>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                disabled={signingOut}
                aria-label="Sign out"
                title="Sign out"
                className="ml-1 inline-flex items-center gap-1.5 rounded-md border border-slate-700/70 bg-navy-900/70 px-2 py-1.5 text-xs font-medium text-slate-300 transition-colors hover:border-rose-400/40 hover:text-rose-200 disabled:opacity-50"
              >
                {signingOut ? <Loader2 size={14} className="animate-spin" /> : <LogOut size={14} />}
                <span className="hidden md:inline">{signingOut ? 'Signing out...' : 'Sign out'}</span>
              </button>
            </div>
          ) : (
            <Link
              to="/login"
              state={{ from: location }}
              className="inline-flex items-center gap-2 rounded-lg bg-cyan-500/15 px-3 py-2 text-xs font-semibold text-cyan-200 ring-1 ring-cyan-400/30 transition-colors hover:bg-cyan-500/25"
            >
              <LogIn size={15} /> Sign in
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}
