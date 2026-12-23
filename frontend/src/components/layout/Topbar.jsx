import { Menu, Bell, Search } from 'lucide-react';

export default function Topbar({ title, subtitle, onMenuClick }) {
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
          <div className="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-cyan-400/30 to-blue-500/30 text-sm font-semibold text-cyan-200 ring-1 ring-cyan-400/30">
            A
          </div>
        </div>
      </div>
    </header>
  );
}
