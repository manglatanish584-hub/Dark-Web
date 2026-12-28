export default function HomePage() {
  return (
    <div className="min-h-screen grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
      <div>
        <h1 className="text-4xl font-bold text-dark-text mb-2">
          Dark Web Threat Actor Intelligence
        </h1>
        <p className="text-muted text-lg">
          Defensive cybersecurity research platform for organizing threat actor
          indicators and visualizing intelligence
        </p>
      </div>
      <div className="border rounded-lg p-6 border-border">
        <h2 className="text-xl font-semibold text-dark-text mb-4">
          System Status
        </h2>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <p className="text-muted text-sm">Backend API</p>
            <p className="text-accent font-medium">✅ Running</p>
          </div>
          <div>
            <p className="text-muted text-sm">Frontend</p>
            <p className="text-accent font-medium">✅ Running</p>
          </div>
        </div>
      </div>
    </div>
  );
}