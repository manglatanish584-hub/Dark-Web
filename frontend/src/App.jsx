import { Navigate, Route, Routes } from 'react-router-dom';
import Layout from './components/layout/Layout';
import Dashboard from './pages/Dashboard';
import ThreatActors from './pages/ThreatActors';
import Intelligence from './pages/Intelligence';
import RelationshipGraphPage from './pages/RelationshipGraph';
import AIAnalysis from './pages/AIAnalysis';
import Reports from './pages/Reports';
import Settings from './pages/Settings';

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/actors" element={<ThreatActors />} />
        <Route path="/intelligence" element={<Intelligence />} />
        <Route path="/graph" element={<RelationshipGraphPage />} />
        <Route path="/analysis" element={<AIAnalysis />} />
        <Route path="/reports" element={<Reports />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
