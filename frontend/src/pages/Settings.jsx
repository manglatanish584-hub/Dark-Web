const envItems = [
  { key: 'VITE_API_BASE_URL', description: 'Frontend API base URL (from frontend/.env).' },
  { key: 'DB_NAME / DB_USER / DB_HOST / DB_PORT', description: 'Backend PostgreSQL connection settings (from backend/.env).' },
  { key: 'CORS_ALLOWED_ORIGINS', description: 'Allowed frontend origins for API access.' },
];

export default function Settings() {
  return (
    <div className="space-y-6">
      <div className="glass-card p-5">
        <h2 className="section-title">Platform Settings</h2>
        <p className="mt-1 text-sm text-slate-400">
          Basic configuration placeholders. Use environment files for local setup; do not hardcode secrets.
        </p>

        <div className="mt-5 space-y-3">
          {envItems.map((item) => (
            <div key={item.key} className="rounded-lg border border-slate-700/50 bg-navy-900/40 p-4">
              <p className="font-mono text-sm text-cyan-300">{item.key}</p>
              <p className="mt-1 text-sm text-slate-400">{item.description}</p>
            </div>
          ))}
        </div>
      </div>

      <div className="glass-card p-5">
        <h3 className="font-semibold text-slate-100">Safety & Scope</h3>
        <ul className="mt-3 list-disc space-y-2 pl-5 text-sm text-slate-400">
          <li>Uses public threat intelligence and fictional/simulated data only.</li>
          <li>No illegal marketplace access or scraping.</li>
          <li>No private-information collection or unauthorized deanonymization.</li>
          <li>Designed for defensive cybersecurity research and analysis workflows.</li>
        </ul>
      </div>
    </div>
  );
}
