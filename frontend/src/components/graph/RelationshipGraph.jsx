import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import cytoscape from 'cytoscape';
import {
  AlertTriangle,
  Loader2,
  Maximize2,
  Network,
  RefreshCw,
  RotateCcw,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { getRelationshipGraph } from '../../services/api';

const NODE_TYPE_STYLES = {
  actor: {
    label: 'Actor',
    color: '#22d3ee',
    dot: 'bg-cyan-400',
    badge: 'bg-cyan-500/10 text-cyan-300 ring-cyan-400/20',
  },
  indicator: {
    label: 'Indicator',
    color: '#3b82f6',
    dot: 'bg-blue-500',
    badge: 'bg-blue-500/10 text-blue-300 ring-blue-400/20',
  },
  activity: {
    label: 'Activity',
    color: '#f59e0b',
    dot: 'bg-amber-400',
    badge: 'bg-amber-500/10 text-amber-300 ring-amber-400/20',
  },
  evidence: {
    label: 'Evidence',
    color: '#a78bfa',
    dot: 'bg-violet-400',
    badge: 'bg-violet-500/10 text-violet-300 ring-violet-400/20',
  },
};

const CY_STYLE = [
  {
    selector: 'node',
    style: {
      label: 'data(label)',
      'font-family': 'Inter, ui-sans-serif, system-ui, sans-serif',
      'font-size': 10,
      color: '#e2e8f0',
      'text-wrap': 'wrap',
      'text-max-width': '110px',
      'text-valign': 'bottom',
      'text-margin-y': 6,
      'text-outline-color': '#070d1a',
      'text-outline-width': 2,
      'background-color': '#38bdf8',
      'border-width': 2,
      'border-color': '#67e8f9',
      width: 28,
      height: 28,
    },
  },
  {
    selector: 'node[type="actor"]',
    style: {
      'background-color': '#22d3ee',
      'border-color': '#a5f3fc',
      shape: 'diamond',
      width: 34,
      height: 34,
    },
  },
  {
    selector: 'node[type="indicator"]',
    style: {
      'background-color': '#3b82f6',
      'border-color': '#93c5fd',
      shape: 'ellipse',
      width: 28,
      height: 28,
    },
  },
  {
    selector: 'node[type="activity"]',
    style: {
      'background-color': '#f59e0b',
      'border-color': '#fcd34d',
      shape: 'round-rectangle',
      width: 34,
      height: 26,
    },
  },
  {
    selector: 'node[type="evidence"]',
    style: {
      'background-color': '#a78bfa',
      'border-color': '#ddd6fe',
      shape: 'hexagon',
      width: 30,
      height: 30,
    },
  },
  {
    selector: 'edge',
    style: {
      width: 1.6,
      'line-color': '#475569',
      'line-style': 'dashed',
      'target-arrow-color': '#64748b',
      'target-arrow-shape': 'triangle',
      'arrow-scale': 0.9,
      'curve-style': 'bezier',
      label: 'data(relationship_type)',
      'font-size': 8,
      color: '#94a3b8',
      'text-rotation': 'autorotate',
      'text-background-color': '#0b1220',
      'text-background-opacity': 0.85,
      'text-background-padding': '2px',
      opacity: 0.85,
    },
  },
  {
    selector: 'node.highlighted',
    style: {
      'border-width': 3,
      'border-color': '#f8fafc',
      'overlay-opacity': 0.12,
    },
  },
  {
    selector: 'edge.highlighted',
    style: {
      width: 2.4,
      'line-color': '#22d3ee',
      'target-arrow-color': '#22d3ee',
      color: '#e2e8f0',
      opacity: 1,
    },
  },
];

const NODE_DETAIL_KEYS = {
  actor: ['aliases', 'confidence_level', 'description', 'created_at'],
  indicator: [
    'value',
    'indicator_type',
    'confidence_level',
    'first_seen',
    'last_seen',
  ],
  activity: ['title', 'activity_type', 'event_date'],
  evidence: [
    'title',
    'source_name',
    'data_classification',
    'collected_at',
  ],
};

const formatKey = (key) => key.replace(/_/g, ' ').replace(/\b\w/g, (m) => m.toUpperCase());

export default function RelationshipGraph({ height = 420 }) {
  const containerRef = useRef(null);
  const cyRef = useRef(null);
  const [graphData, setGraphData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [selectedNodeId, setSelectedNodeId] = useState(null);
  const [refreshKey, setRefreshKey] = useState(0);

  const loadGraph = useCallback(() => setRefreshKey((key) => key + 1), []);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);

    getRelationshipGraph()
      .then((response) => {
        if (!cancelled) setGraphData(response.data);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err?.response?.data?.detail || err?.message || 'Failed to load relationship graph.');
          setGraphData(null);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [refreshKey]);

  const nodes = useMemo(() => graphData?.nodes || [], [graphData]);
  const edges = useMemo(() => graphData?.edges || [], [graphData]);
  const nodeById = useMemo(
    () => new Map(nodes.map((node) => [node.id, node])),
    [nodes]
  );

  const selectedNode = selectedNodeId ? nodeById.get(selectedNodeId) || null : null;
  const connectedEdges = useMemo(() => {
    if (!selectedNodeId) return [];
    return edges.filter(
      (edge) => edge.source === selectedNodeId || edge.target === selectedNodeId
    );
  }, [edges, selectedNodeId]);

  useEffect(() => {
    if (!containerRef.current || !nodes.length) {
      cyRef.current = null;
      return undefined;
    }

    const elements = [
      ...nodes.map((node) => ({
        data: { ...node, label: node.label, type: node.type },
      })),
      ...edges.map((edge) => ({
        data: {
          id: edge.id,
          source: edge.source,
          target: edge.target,
          label: edge.relationship_type,
          relationship_type: edge.relationship_type,
        },
      })),
    ];

    const cy = cytoscape({
      container: containerRef.current,
      elements,
      style: CY_STYLE,
      layout: { name: 'cose', animate: false, padding: 40, idealEdgeLength: 95 },
      minZoom: 0.25,
      maxZoom: 3,
      wheelSensitivity: 0.25,
      userZoomingEnabled: true,
      userPanningEnabled: true,
      boxSelectionEnabled: false,
    });
    cyRef.current = cy;
    cy.fit(undefined, 40);

    cy.on('tap', 'node', (event) => setSelectedNodeId(event.target.id()));
    cy.on('tap', (event) => {
      if (event.target === cy) setSelectedNodeId(null);
    });

    const observer =
      typeof ResizeObserver !== 'undefined'
        ? new ResizeObserver(() => cy.resize())
        : null;
    if (observer) observer.observe(containerRef.current);

    return () => {
      if (observer) observer.disconnect();
      cy.destroy();
      cyRef.current = null;
    };
  }, [nodes, edges]);

  useEffect(() => {
    const cy = cyRef.current;
    if (!cy) return;
    cy.elements().removeClass('highlighted');
    if (!selectedNodeId) return;
    const node = cy.getElementById(selectedNodeId);
    if (node.empty()) return;
    node.addClass('highlighted');
    node.connectedEdges().addClass('highlighted');
  }, [selectedNodeId, graphData]);

  const zoomBy = (factor) => {
    const cy = cyRef.current;
    if (!cy) return;
    const level = Math.min(3, Math.max(0.25, cy.zoom() * factor));
    cy.zoom({
      level,
      renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 },
    });
  };

  const fitGraph = () => cyRef.current?.fit(undefined, 40);

  const resetLayout = () => {
    const cy = cyRef.current;
    if (!cy) return;
    cy.layout({ name: 'cose', animate: false, padding: 40, idealEdgeLength: 95 }).run();
    cy.fit(undefined, 40);
  };

  const controlButton =
    'inline-flex items-center gap-1.5 rounded-lg border border-slate-700/70 bg-navy-900/80 px-2.5 py-1.5 text-xs font-medium text-slate-300 transition-colors hover:border-cyan-400/40 hover:text-cyan-300 disabled:opacity-40';

  return (
    <div className="glass-card overflow-hidden">
      <div className="flex flex-col gap-3 border-b border-slate-700/50 px-5 py-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <div className="flex items-center gap-2">
            <Network size={18} className="text-cyan-300" />
            <h2 className="section-title">Relationship Graph</h2>
          </div>
          <p className="mt-1 text-sm text-slate-400">
            Live associations from <span className="font-mono text-xs text-cyan-300">GET /api/relationships/graph/</span>
            {' '}• fictional/simulated records only
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {Object.entries(NODE_TYPE_STYLES).map(([type, info]) => (
            <span
              key={type}
              className="inline-flex items-center gap-1.5 rounded-full bg-navy-900/70 px-2.5 py-1 text-xs text-slate-300 ring-1 ring-slate-700/60"
            >
              <span className={`h-2.5 w-2.5 rounded-full ${info.dot}`} />
              {info.label}
            </span>
          ))}
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-700/40 bg-navy-900/40 px-5 py-2.5">
        <div className="flex flex-wrap items-center gap-2 text-xs text-slate-400">
          <span>Nodes: <strong className="text-slate-200">{loading ? '—' : graphData?.meta?.node_count ?? nodes.length}</strong></span>
          <span className="text-slate-600">•</span>
          <span>Associations: <strong className="text-slate-200">{loading ? '—' : graphData?.meta?.edge_count ?? edges.length}</strong></span>
          {graphData?.meta?.all_evidence_simulated && (
            <>
              <span className="text-slate-600">•</span>
              <span className="text-violet-300">All evidence simulated</span>
            </>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button type="button" onClick={() => zoomBy(1.25)} disabled={!nodes.length} className={controlButton} title="Zoom in">
            <ZoomIn size={14} /> Zoom In
          </button>
          <button type="button" onClick={() => zoomBy(0.8)} disabled={!nodes.length} className={controlButton} title="Zoom out">
            <ZoomOut size={14} /> Zoom Out
          </button>
          <button type="button" onClick={fitGraph} disabled={!nodes.length} className={controlButton} title="Fit graph to screen">
            <Maximize2 size={14} /> Fit
          </button>
          <button type="button" onClick={resetLayout} disabled={!nodes.length} className={controlButton} title="Reset layout and fit">
            <RotateCcw size={14} /> Relayout
          </button>
          <button type="button" onClick={loadGraph} disabled={loading} className={controlButton} title="Reload graph data">
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} /> Refresh
          </button>
        </div>
      </div>

      <div className="border-b border-amber-400/20 bg-amber-400/5 px-5 py-2.5 text-xs text-amber-200/90">
        <strong>Possible associations only — not confirmed attribution.</strong>{' '}
        {graphData?.disclaimer || 'Edges represent existing recorded associations requiring analyst review; they are not proof of identity or attribution.'}
      </div>

      {loading ? (
        <div className="flex flex-col items-center justify-center gap-2 text-slate-400" style={{ height }}>
          <Loader2 size={22} className="animate-spin text-cyan-300" />
          <span className="text-sm">Loading relationship graph...</span>
        </div>
      ) : error ? (
        <div className="flex flex-col items-center justify-center gap-3 px-5 text-center" style={{ height }}>
          <AlertTriangle size={24} className="text-rose-400" />
          <div>
            <p className="text-sm font-medium text-rose-300">Unable to load relationship graph</p>
            <p className="mt-1 text-xs text-slate-400">{error}</p>
          </div>
          <button type="button" onClick={loadGraph} className={controlButton}>
            <RefreshCw size={14} /> Retry
          </button>
        </div>
      ) : !nodes.length ? (
        <div className="flex flex-col items-center justify-center gap-2 text-slate-400" style={{ height }}>
          <Network size={24} className="text-slate-500" />
          <p className="text-sm font-medium text-slate-300">No graph records available</p>
          <p className="text-xs text-slate-500">Load fictional sample records or add relationships to see associations here.</p>
        </div>
      ) : (
        <div ref={containerRef} style={{ height }} className="w-full bg-navy-950/40" />
      )}

      {!loading && !error && selectedNode && (
        <div className="border-t border-slate-700/50 bg-navy-900/50 p-5">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ${
                    NODE_TYPE_STYLES[selectedNode.type]?.badge || 'bg-slate-500/10 text-slate-300 ring-slate-400/20'
                  }`}
                >
                  {NODE_TYPE_STYLES[selectedNode.type]?.label || selectedNode.type}
                </span>
                <span className="font-mono text-xs text-slate-500">{selectedNode.id}</span>
              </div>
              <h3 className="mt-2 break-words text-base font-semibold text-slate-100">{selectedNode.label}</h3>
            </div>
            <button
              type="button"
              onClick={() => setSelectedNodeId(null)}
              className="rounded-md p-1 text-slate-400 hover:bg-navy-700 hover:text-slate-100"
              aria-label="Close node details"
            >
              <X size={16} />
            </button>
          </div>

          <dl className="mt-3 grid gap-x-6 gap-y-2 sm:grid-cols-2">
            {(NODE_DETAIL_KEYS[selectedNode.type] || [])
              .filter((key) => selectedNode[key] !== undefined && selectedNode[key] !== null && selectedNode[key] !== '')
              .map((key) => (
                <div key={key} className="min-w-0 text-sm">
                  <dt className="text-xs uppercase tracking-wide text-slate-500">{formatKey(key)}</dt>
                  <dd className="mt-0.5 break-words text-slate-200">{String(selectedNode[key])}</dd>
                </div>
              ))}
          </dl>

          <div className="mt-4 border-t border-slate-700/40 pt-3">
            <p className="text-xs font-medium uppercase tracking-wide text-slate-400">
              Recorded associations ({connectedEdges.length})
            </p>
            {!connectedEdges.length ? (
              <p className="mt-2 text-xs text-slate-500">No recorded relationships for this node.</p>
            ) : (
              <ul className="mt-2 space-y-2">
                {connectedEdges.map((edge) => {
                  const isSource = edge.source === selectedNodeId;
                  const otherId = isSource ? edge.target : edge.source;
                  const other = nodeById.get(otherId);
                  return (
                    <li
                      key={edge.id}
                      className="rounded-lg border border-slate-700/50 bg-navy-800/60 px-3 py-2 text-xs"
                    >
                      <div className="flex flex-wrap items-center gap-2 text-slate-200">
                        <span className="text-slate-500">{isSource ? '→' : '←'}</span>
                        <span className="font-medium text-cyan-300">{edge.relationship_type}</span>
                        <span className="text-slate-400">{other?.label || otherId}</span>
                        {edge.confidence_level && (
                          <span className="rounded bg-slate-700/60 px-1.5 py-0.5 text-slate-300">
                            confidence: {edge.confidence_level}
                          </span>
                        )}
                      </div>
                      <p className="mt-1 text-slate-500">
                        Evidence: {edge.evidence ? `${edge.evidence.title} (${edge.evidence.data_classification})` : 'No evidence reference'}
                        {' • '}
                        {edge.association_notice || 'Possible association only; not proof of identity or attribution.'}
                      </p>
                    </li>
                  );
                })}
              </ul>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
