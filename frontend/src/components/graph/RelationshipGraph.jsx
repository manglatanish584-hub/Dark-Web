import { useEffect, useRef } from 'react';
import cytoscape from 'cytoscape';

const elements = [
  // Actors
  { data: { id: 'a1', label: 'Crimson Fox', type: 'actor' } },
  { data: { id: 'a2', label: 'Azure Mantis', type: 'actor' } },
  { data: { id: 'a3', label: 'Night Viper', type: 'actor' } },
  // Indicators / infra (fictional/sample)
  { data: { id: 'i1', label: 'malicious-example[.]com', type: 'indicator' } },
  { data: { id: 'i2', label: '198.51.100.23', type: 'indicator' } },
  { data: { id: 'i3', label: 'Sample Hash', type: 'indicator' } },
  // Campaign
  { data: { id: 'c1', label: 'Campaign Alpha (Simulated)', type: 'campaign' } },
  // Edges
  { data: { source: 'a1', target: 'c1', label: 'linked' } },
  { data: { source: 'a2', target: 'c1', label: 'linked' } },
  { data: { source: 'c1', target: 'i1', label: 'uses' } },
  { data: { source: 'c1', target: 'i2', label: 'uses' } },
  { data: { source: 'a2', target: 'i3', label: 'associated' } },
  { data: { source: 'a3', target: 'i1', label: 'observed' } },
];

const style = [
  {
    selector: 'node',
    style: {
      label: 'data(label)',
      color: '#e2e8f0',
      'font-size': 10,
      'text-wrap': 'wrap',
      'text-max-width': 80,
      'text-valign': 'bottom',
      'text-margin-y': 6,
      'background-color': '#38bdf8',
      'border-width': 1,
      'border-color': '#67e8f9',
      width: 28,
      height: 28,
    },
  },
  {
    selector: 'node[type="actor"]',
    style: { 'background-color': '#22d3ee', 'border-color': '#a5f3fc', width: 34, height: 34 },
  },
  {
    selector: 'node[type="indicator"]',
    style: { 'background-color': '#3b82f6', 'border-color': '#93c5fd' },
  },
  {
    selector: 'node[type="campaign"]',
    style: { 'background-color': '#f59e0b', 'border-color': '#fcd34d', width: 32, height: 32 },
  },
  {
    selector: 'edge',
    style: {
      width: 1.5,
      'line-color': '#475569',
      'target-arrow-color': '#64748b',
      'target-arrow-shape': 'triangle',
      'curve-style': 'bezier',
      opacity: 0.9,
    },
  },
  {
    selector: ':selected',
    style: {
      'border-width': 2,
      'border-color': '#f8fafc',
      'line-color': '#22d3ee',
      'target-arrow-color': '#22d3ee',
    },
  },
];

export default function RelationshipGraph({ height = 420 }) {
  const containerRef = useRef(null);
  const cyRef = useRef(null);

  useEffect(() => {
    if (!containerRef.current) return;

    cyRef.current = cytoscape({
      container: containerRef.current,
      elements,
      style,
      layout: { name: 'cose', animate: false, padding: 30 },
      minZoom: 0.5,
      maxZoom: 2,
    });

    return () => {
      cyRef.current?.destroy();
    };
  }, []);

  return (
    <div className="glass-card overflow-hidden">
      <div className="flex items-center justify-between border-b border-slate-700/50 px-5 py-4">
        <div>
          <h2 className="section-title">Relationship Graph (Placeholder)</h2>
          <p className="mt-1 text-sm text-slate-400">
            Sample visualization of actor-indicator-campaign links. No real identities.
          </p>
        </div>
        <div className="flex gap-3 text-xs text-slate-400">
          <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full bg-cyan-400" />Actor</span>
          <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full bg-blue-500" />Indicator</span>
          <span className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full bg-amber-400" />Campaign</span>
        </div>
      </div>
      <div ref={containerRef} style={{ height }} className="bg-navy-950/40" />
    </div>
  );
}
