import { Link } from 'react-router-dom';
import { AlertTriangle } from 'lucide-react';

function relatedLink(item) {
  if (item.entity_type === 'indicator') return `/intelligence/${item.id}`;
  if (item.entity_type === 'actor') return `/actors/${item.id}`;
  return null;
}

export default function SimilarityResults({ result }) {
  if (!result) return null;
  const items = result.results || [];

  return (
    <div className="mt-4 space-y-3">
      <div className="rounded-lg border border-amber-400/20 bg-amber-500/5 p-3 text-xs text-amber-200/90">
        <div className="flex items-start gap-2">
          <AlertTriangle size={14} className="mt-0.5 shrink-0" />
          <span>{result.disclaimer || 'Possible association only. Requires analyst review.'}</span>
        </div>
      </div>

      {items.length === 0 ? (
        <p className="text-sm text-slate-400">No similar records found above the threshold.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="min-w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-700/60 text-slate-400">
                <th className="px-3 py-2 font-medium">Type</th>
                <th className="px-3 py-2 font-medium">Record</th>
                <th className="px-3 py-2 font-medium">Score</th>
                <th className="px-3 py-2 font-medium">Why</th>
                <th className="px-3 py-2 font-medium">Open</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item, idx) => {
                const link = relatedLink(item);
                const label = item.label || `#${item.id}`;
                const why = item.matching_terms?.length
                  ? `Matched: ${item.matching_terms.slice(0, 5).join(', ')}`
                  : 'Lexical overlap';
                return (
                  <tr key={`${item.entity_type}-${item.id}-${idx}`} className="border-b border-slate-800/80">
                    <td className="px-3 py-2 text-slate-400">{item.entity_type}</td>
                    <td className="max-w-[280px] truncate px-3 py-2 text-slate-200" title={label}>{label}</td>
                    <td className="px-3 py-2 font-mono text-xs text-cyan-300">
                      {Number(item.similarity_score ?? 0).toFixed(3)}
                    </td>
                    <td className="max-w-[280px] truncate px-3 py-2 text-xs text-slate-400" title={why}>{why}</td>
                    <td className="px-3 py-2">
                      {link ? (
                        <Link to={link} className="text-xs text-cyan-300 hover:text-cyan-200">View</Link>
                      ) : (
                        <span className="text-xs text-slate-500">—</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
