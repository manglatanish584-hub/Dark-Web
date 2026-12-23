import RelationshipGraph from '../components/graph/RelationshipGraph';

export default function RelationshipGraphPage() {
  return (
    <div className="space-y-6">
      <div className="glass-card p-5">
        <h2 className="section-title">Graph Exploration</h2>
        <p className="mt-1 text-sm text-slate-400">
          This is a placeholder relationship view using fictional sample entities. Future phases will connect
          this view to vetted intelligence data and relationship analysis APIs.
        </p>
      </div>
      <RelationshipGraph height={560} />
    </div>
  );
}
