import { Link, Navigate, useLocation } from 'react-router-dom';
import { Loader2, ShieldAlert } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';

export default function ProtectedRoute({ children, requireStaff = false }) {
  const { loading, isAuthenticated, isStaff, sessionExpired } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="glass-card flex flex-col items-center justify-center gap-3 py-16 text-slate-400">
        <Loader2 size={24} className="animate-spin text-cyan-300" />
        <span className="text-sm">Checking authentication...</span>
      </div>
    );
  }

  if (!isAuthenticated) {
    return (
      <Navigate
        to="/login"
        state={{ from: location, expired: sessionExpired }}
        replace
      />
    );
  }

  if (requireStaff && !isStaff) {
    return (
      <div className="glass-card flex flex-col items-center justify-center gap-3 py-16 text-center">
        <ShieldAlert size={28} className="text-amber-300" />
        <div>
          <p className="text-base font-semibold text-slate-100">Staff access required</p>
          <p className="mt-1 text-sm text-slate-400">
            Your account does not have staff permissions for this section.
          </p>
        </div>
        <Link
          to="/"
          className="mt-2 inline-flex items-center rounded-lg border border-cyan-400/30 bg-cyan-500/10 px-4 py-2 text-xs font-medium text-cyan-200 hover:bg-cyan-500/20"
        >
          Return to Dashboard
        </Link>
      </div>
    );
  }

  return children;
}
