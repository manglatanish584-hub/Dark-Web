import { Navigate, Route, Routes } from 'react-router-dom';
import Layout from './components/layout/Layout';
import ProtectedRoute from './components/auth/ProtectedRoute';
import Dashboard from './pages/Dashboard';
import ThreatActors from './pages/ThreatActors';
import Intelligence from './pages/Intelligence';
import RelationshipGraphPage from './pages/RelationshipGraph';
import AIAnalysis from './pages/AIAnalysis';
import Login from './pages/Login';
import Reports from './pages/Reports';
import Settings from './pages/Settings';

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route element={<Layout />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/actors" element={<ThreatActors />} />
        <Route path="/intelligence" element={<Intelligence />} />
        <Route path="/graph" element={<RelationshipGraphPage />} />
        <Route path="/analysis" element={<AIAnalysis />} />
        <Route
          path="/reports"
          element={
            <ProtectedRoute>
              <Reports />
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
  );
}
