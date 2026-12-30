import { lazy, Suspense } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import ProtectedRoute from './components/auth/ProtectedRoute';

const Layout = lazy(() => import('./components/layout/Layout'));
const Dashboard = lazy(() => import('./pages/Dashboard'));
const ThreatActors = lazy(() => import('./pages/ThreatActors'));
const Intelligence = lazy(() => import('./pages/Intelligence'));
const RelationshipGraphPage = lazy(() => import('./pages/RelationshipGraph'));
const AIAnalysis = lazy(() => import('./pages/AIAnalysis'));
const RiskDashboard = lazy(() => import('./pages/RiskDashboard'));
const ActorDetails = lazy(() => import('./pages/ActorDetails'));
const IndicatorDetails = lazy(() => import('./pages/IndicatorDetails'));
const Login = lazy(() => import('./pages/Login'));
const Reports = lazy(() => import('./pages/Reports'));
const Cases = lazy(() => import('./pages/Cases'));
const CaseDetails = lazy(() => import('./pages/CaseDetails'));
const NotificationPage = lazy(() => import('./pages/NotificationPage'));
const Settings = lazy(() => import('./pages/Settings'));
const FeedManagement = lazy(() => import('./pages/FeedManagement'));

function RouteFallback() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-navy-950 px-4">
      <div className="glass-card flex items-center gap-3 px-6 py-4 text-slate-400">
        <Loader2 size={20} className="animate-spin text-cyan-300" />
        <span className="text-sm">Loading...</span>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <Suspense fallback={<RouteFallback />}>
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route element={<Layout />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/actors" element={<ThreatActors />} />
          <Route path="/intelligence" element={<Intelligence />} />
          <Route path="/graph" element={<RelationshipGraphPage />} />
          <Route path="/analysis" element={<AIAnalysis />} />
          <Route
            path="/actors/:id"
            element={
              <ProtectedRoute>
                <ActorDetails />
              </ProtectedRoute>
            }
          />
          <Route
            path="/intelligence/:id"
            element={
              <ProtectedRoute>
                <IndicatorDetails />
              </ProtectedRoute>
            }
          />
          <Route
            path="/risk-assessment"
            element={
              <ProtectedRoute>
                <RiskDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/cases"
            element={
              <ProtectedRoute>
                <Cases />
              </ProtectedRoute>
            }
          />
          <Route
            path="/cases/:id"
            element={
              <ProtectedRoute>
                <CaseDetails />
              </ProtectedRoute>
            }
          />
          <Route
            path="/reports"
            element={
              <ProtectedRoute>
                <Reports />
              </ProtectedRoute>
            }
          />
          <Route
            path="/notifications"
            element={
              <ProtectedRoute>
                <NotificationPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/feeds"
            element={
              <ProtectedRoute requireStaff>
                <FeedManagement />
              </ProtectedRoute>
            }
          />
          <Route
            path="/settings"
            element={
              <ProtectedRoute requireStaff>
                <Settings />
              </ProtectedRoute>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </Suspense>
  );
}
