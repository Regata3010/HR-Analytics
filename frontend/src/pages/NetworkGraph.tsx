import { useEffect, useRef, useState, useCallback } from "react";
import ForceGraph2D from "react-force-graph-2d";
import type {
  NetworkNode,
  NetworkGraph as NetworkGraphData,
} from "../api/network";
import {
  listNetworkFiles,
  getNetworkGraph,
} from "../api/network";

// Department → colour mapping (stable)
const DEPT_COLOURS = [
  "#6366f1", "#f59e0b", "#10b981", "#ef4444",
  "#3b82f6", "#ec4899", "#14b8a6", "#f97316",
  "#8b5cf6", "#84cc16",
];
const deptColourMap: Record<string, string> = {};
let colourIdx = 0;
function colourFor(dept: string): string {
  if (!deptColourMap[dept]) {
    deptColourMap[dept] = DEPT_COLOURS[colourIdx % DEPT_COLOURS.length];
    colourIdx++;
  }
  return deptColourMap[dept];
}

function StatCard({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <div className="bg-white rounded-lg border border-gray-200 p-4">
      <p className="text-xs text-gray-500 mb-1">{label}</p>
      <p className="text-2xl font-bold text-gray-900">{value}</p>
      {sub && <p className="text-xs text-gray-400 mt-1">{sub}</p>}
    </div>
  );
}

export default function NetworkGraph() {
  const [files, setFiles] = useState<{ filename: string; path: string; size_kb: number }[]>([]);
  const [selectedFile, setSelectedFile] = useState("");
  const [buFilter, setBuFilter] = useState("");
  const [graph, setGraph] = useState<NetworkGraphData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [selectedNode, setSelectedNode] = useState<NetworkNode | null>(null);
  const [highlightNode, setHighlightNode] = useState<string | null>(null);
  const [dimensions, setDimensions] = useState({ w: 800, h: 560 });
  const containerRef = useRef<HTMLDivElement>(null);
  const graphRef = useRef<any>(null);

  useEffect(() => {
    listNetworkFiles().then(setFiles).catch(() => {});
  }, []);

  useEffect(() => {
    const obs = new ResizeObserver((entries) => {
      const e = entries[0];
      if (e) setDimensions({ w: Math.floor(e.contentRect.width), h: 560 });
    });
    if (containerRef.current) obs.observe(containerRef.current);
    return () => obs.disconnect();
  }, []);

  async function loadGraph() {
    if (!selectedFile) return;
    setLoading(true);
    setError("");
    setSelectedNode(null);
    try {
      const data = await getNetworkGraph(selectedFile, { bu: buFilter || undefined });
      setGraph(data);
      // Reset colour map so dept colours are consistent
      Object.keys(deptColourMap).forEach((k) => delete deptColourMap[k]);
      colourIdx = 0;
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  const handleNodeClick = useCallback((node: any) => {
    setSelectedNode(node as NetworkNode);
    setHighlightNode(node.id);
  }, []);

  const nodeCanvasObject = useCallback(
    (node: any, ctx: CanvasRenderingContext2D, globalScale: number) => {
      const size = (node.pagerank_size ?? 4) * 2.5;
      const dept = node.department || "Unknown";
      const colour = node.is_isolated
        ? "#d1d5db"
        : node.is_giver_only
        ? "#fbbf24"
        : colourFor(dept);
      const isHighlighted = highlightNode === node.id;

      ctx.beginPath();
      ctx.arc(node.x, node.y, size, 0, 2 * Math.PI);
      ctx.fillStyle = colour;
      ctx.fill();

      if (isHighlighted) {
        ctx.strokeStyle = "#1e40af";
        ctx.lineWidth = 2.5 / globalScale;
        ctx.stroke();
      }

      // Label only when zoomed in enough
      if (globalScale > 1.8 || isHighlighted) {
        const label = node.id.split(" ")[0]; // first name only
        ctx.font = `${Math.max(8, 10 / globalScale)}px sans-serif`;
        ctx.textAlign = "center";
        ctx.textBaseline = "top";
        ctx.fillStyle = "#1f2937";
        ctx.fillText(label, node.x, node.y + size + 2 / globalScale);
      }
    },
    [highlightNode]
  );

  const graphData = graph
    ? {
        nodes: graph.nodes.map((n) => ({ ...n })),
        links: graph.edges.map((e) => ({
          source: e.source,
          target: e.target,
          value: e.weight,
        })),
      }
    : { nodes: [], links: [] };

  const bus = graph?.stats.business_units ?? [];
  const depts = graph?.stats.departments ?? [];

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Recognition Network</h1>
        <p className="text-sm text-gray-500 mt-1">
          Force-directed graph of who recognises whom. Node size = influence (PageRank). Colour = department.
        </p>
      </div>

      {/* Controls */}
      <div className="bg-white rounded-xl border border-gray-200 p-4 flex flex-wrap gap-4 items-end">
        <div className="flex-1 min-w-48">
          <label className="block text-xs font-medium text-gray-600 mb-1">Annotated File</label>
          <select
            className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
            value={selectedFile}
            onChange={(e) => setSelectedFile(e.target.value)}
          >
            <option value="">Select a file…</option>
            {files.map((f) => (
              <option key={f.path} value={f.path}>
                {f.filename} ({f.size_kb} KB)
              </option>
            ))}
          </select>
        </div>
        <div className="w-48">
          <label className="block text-xs font-medium text-gray-600 mb-1">Filter by Business Unit</label>
          <select
            className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
            value={buFilter}
            onChange={(e) => setBuFilter(e.target.value)}
          >
            <option value="">All BUs</option>
            {bus.map((b) => (
              <option key={b} value={b}>{b}</option>
            ))}
          </select>
        </div>
        <button
          type="button"
          onClick={loadGraph}
          disabled={!selectedFile || loading}
          className="px-5 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
        >
          {loading ? "Building…" : "Build Graph"}
        </button>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-sm text-red-700">{error}</div>
      )}

      {graph && (
        <>
          {/* Stat cards */}
          <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-6 gap-4">
            <StatCard label="Employees" value={graph.stats.total_employees} />
            <StatCard label="Awards" value={graph.stats.total_awards.toLocaleString()} />
            <StatCard label="Connections" value={graph.stats.total_edges} />
            <StatCard
              label="Isolated"
              value={graph.stats.isolated_employees}
              sub="never recognised"
            />
            <StatCard
              label="Givers Only"
              value={graph.stats.giver_only_employees}
              sub="give but never receive"
            />
            <StatCard
              label="Reciprocal Pairs"
              value={graph.stats.reciprocal_pairs}
              sub="A↔B both recognised each other"
            />
          </div>

          {/* Top connector banner */}
          <div className="bg-indigo-50 border border-indigo-200 rounded-lg p-3 text-sm text-indigo-800">
            🏆 <strong>Top Connector:</strong> {graph.stats.top_connector} — highest recognition influence in the network.
          </div>

          {/* Legend */}
          <div className="flex flex-wrap gap-4 text-xs text-gray-600">
            {depts.map((d) => (
              <span key={d} className="flex items-center gap-1.5">
                <span
                  className="inline-block w-3 h-3 rounded-full"
                  style={{ background: colourFor(d) }}
                />
                {d}
              </span>
            ))}
            <span className="flex items-center gap-1.5">
              <span className="inline-block w-3 h-3 rounded-full bg-gray-300" />
              Never recognised
            </span>
            <span className="flex items-center gap-1.5">
              <span className="inline-block w-3 h-3 rounded-full bg-yellow-400" />
              Giver only
            </span>
          </div>

          {/* Graph + node panel */}
          <div className="flex gap-4">
            <div
              ref={containerRef}
              className="flex-1 bg-gray-950 rounded-xl overflow-hidden border border-gray-800"
              style={{ minHeight: 560 }}
            >
              <ForceGraph2D
                ref={graphRef}
                graphData={graphData}
                width={dimensions.w}
                height={dimensions.h}
                nodeCanvasObject={nodeCanvasObject}
                nodeLabel={(node: any) =>
                  `${node.id} | ${node.department} | Awards received: ${node.in_degree} | Given: ${node.out_degree}`
                }
                linkColor={() => "rgba(99,102,241,0.25)"}
                linkWidth={(link: any) => Math.min(link.value * 0.5, 4)}
                linkDirectionalArrowLength={3}
                linkDirectionalArrowRelPos={1}
                onNodeClick={handleNodeClick}
                cooldownTicks={120}
                backgroundColor="#030712"
              />
            </div>

            {/* Node detail panel */}
            {selectedNode && (
              <div className="w-72 bg-white rounded-xl border border-gray-200 p-5 space-y-3 text-sm self-start">
                <div className="flex justify-between items-start">
                  <h3 className="font-bold text-gray-900 text-base">{selectedNode.id}</h3>
                  <button
                    type="button"
                    onClick={() => { setSelectedNode(null); setHighlightNode(null); }}
                    className="text-gray-400 hover:text-gray-600 text-lg leading-none"
                  >
                    ×
                  </button>
                </div>
                <div
                  className="text-xs font-medium px-2 py-0.5 rounded-full inline-block text-white"
                  style={{ background: colourFor(selectedNode.department || "Unknown") }}
                >
                  {selectedNode.department || "Unknown dept"}
                </div>
                <div className="space-y-1.5 text-gray-700">
                  <p><span className="text-gray-400">Title:</span> {selectedNode.job_title || "—"}</p>
                  <p><span className="text-gray-400">BU:</span> {selectedNode.business_unit || "—"}</p>
                  <hr className="border-gray-100" />
                  <p><span className="text-gray-400">Awards received:</span> <strong>{selectedNode.in_degree}</strong></p>
                  <p><span className="text-gray-400">Awards given:</span> <strong>{selectedNode.out_degree}</strong></p>
                  <p><span className="text-gray-400">Unique nominators:</span> <strong>{selectedNode.unique_nominators}</strong></p>
                  <p><span className="text-gray-400">Category diversity:</span> <strong>{selectedNode.category_diversity}</strong></p>
                  <p><span className="text-gray-400">Top category:</span> {selectedNode.top_category || "—"}</p>
                  <p>
                    <span className="text-gray-400">Last recognised:</span>{" "}
                    {selectedNode.days_since_last_recognition != null
                      ? `${selectedNode.days_since_last_recognition} days ago`
                      : "Never"}
                  </p>
                  <hr className="border-gray-100" />
                  <p>
                    <span className="text-gray-400">PageRank:</span>{" "}
                    <strong>{selectedNode.pagerank.toFixed(5)}</strong>
                  </p>
                  {selectedNode.is_isolated && (
                    <div className="bg-red-50 border border-red-200 rounded px-2 py-1 text-red-700 text-xs">
                      ⚠️ Never recognised — potential flight risk
                    </div>
                  )}
                  {selectedNode.is_giver_only && (
                    <div className="bg-yellow-50 border border-yellow-200 rounded px-2 py-1 text-yellow-700 text-xs">
                      ⚡ Gives recognition but never receives it
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>

          <p className="text-xs text-gray-400">
            Tip: Scroll to zoom · Drag to pan · Click a node to inspect · Zoom in to see names
          </p>
        </>
      )}
    </div>
  );
}
