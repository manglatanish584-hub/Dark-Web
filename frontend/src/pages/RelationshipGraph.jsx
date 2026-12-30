import RelationshipGraph from '../components/graph/RelationshipGraph';
import ActivityTimeline from '../components/intelligence/ActivityTimeline';

export default function RelationshipGraphPage() {
  return (
    <div className="space-y-6">
      <div className="glass-card p-5">
        <h2 className="section-title">Graph &amp; Timeline Exploration</h2>
        <p className="mt-1 text-sm text-slate-400">
          Interactive associations and chronological events loaded live from the backend APIs using
          fictional/simulated records. Connections indicate possible associations only, not confirmed
          attribution or proof of identity.
        </p>
      </div>
      <RelationshipGraph height={560} />
      <ActivityTimeline />
    </div>
  );
}
