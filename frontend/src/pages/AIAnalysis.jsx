import { BrainCircuit, Sparkles, Database } from 'lucide-react';

const planned = [
  {
    title: 'Indicator Clustering',
    description: 'Group related indicators using similarity features from vetted datasets.',
    icon: Database,
  },
  {
    title: 'NLP Enrichment',
    description: 'Extract entities and keywords from public threat reports (future phase).',
    icon: Sparkles,
  },
  {
    title: 'Risk Scoring',
    description: 'Assist analysts with explainable risk scoring based on known signals.',
    icon: BrainCircuit,
  },
];

export default function AIAnalysis() {
  return (
    <div className="space-y-6">
      <div className="glass-card p-5">
        <h2 className="section-title">AI / ML Analysis (Planned)</h2>
        <p className="mt-1 text-sm text-slate-400">
          This module is reserved for future defensive analysis features. No automated deanonymization or
          unauthorized tracking will be implemented.
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        {planned.map(({ title, description, icon: Icon }) => (
          <div key={title} className="glass-card p-5">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-cyan-400/10 text-cyan-300 ring-1 ring-cyan-400/20">
              <Icon size={20} />
            </div>
            <h3 className="mt-4 font-semibold text-slate-100">{title}</h3>
            <p className="mt-2 text-sm text-slate-400">{description}</p>
            <p className="mt-4 text-xs text-slate-500">Status: Not implemented</p>
          </div>
        ))}
      </div>
    </div>
  );
}
