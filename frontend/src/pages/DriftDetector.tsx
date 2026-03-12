import { useEffect, useState } from "react";
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, BarChart, Bar, Legend,
} from "recharts";
import { listDriftFiles, detectDrift } from "../api/drift";
import type { DriftResult, DriftCluster, DriftMessage } from "../api/drift";

const CLUSTER_COLOURS = [
  "#6366f1", "#10b981", "#f59e0b", "#ef4444",
  "#3b82f6", "#ec4899", "#14b8a6", "#f97316",
];

function driftColour(score: number): string {
  if (score >= 0.85) return "#ef4444";
  if (score >= 0.75) return "#f97316";
  if (score >= 0.65) return "#f59e0b";
  return "#10b981";
}

function DriftBadge({ score }: { score: number }) {
  const colour = driftColour(score);
  const label = score >= 0.85 ? "High" : score >= 0.75 ? "Moderate" : "Low";
  return (
    <span
      className="text-xs font-semibold px-2 py-0.5 rounded-full"
      style={{ background: colour + "22", color: colour }}
    >
      {label} {score.toFixed(2)}
    </span>
  );
}

export default function DriftDetector() {
  const [files, setFiles] = useState<{ filename: string; path: string; size_kb: number }[]>([]);
  const [selectedFile, setSelectedFile] = useState("");
  const [threshold, setThreshold] = useState(0.65);
  const [nClusters, setNClusters] = useState(4);
  const [nameClusters, setNameClusters] = useState(false);
  const [result, setResult] = useState<DriftResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [activeTab, setActiveTab] = useState<"timeline" | "categories" | "clusters" | "messages">("timeline");
  const [selectedCluster, setSelectedCluster] = useState<DriftCluster | null>(null);

  useEffect(() => {
    listDriftFiles().then(setFiles).catch(() => {});
  }, []);

  async function run() {
    if (!selectedFile) return;
    setLoading(true);
    setError("");
    setResult(null);
    setSelectedCluster(null);
    try {
      const data = await detectDrift(selectedFile, {
        threshold,
        n_clusters: nClusters,
        name_clusters: nameClusters,
      });
      setResult(data);
      setActiveTab("timeline");
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  const tabs = [
    { id: "timeline",   label: "Drift Timeline" },
    { id: "categories", label: "By Category" },
    { id: "clusters",   label: `Emerging Themes (${result?.clusters.length ?? 0})` },
    { id: "messages",   label: `Drifting Messages (${result?.drifting_count ?? 0})` },
  ] as const;

  // Filter messages by cluster when one is selected
  const displayedMessages = result
    ? selectedCluster != null
      ? result.top_drifting_messages.filter((m) => m.cluster_id === selectedCluster.cluster_id)
      : result.top_drifting_messages
    : [];

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Taxonomy Drift Detector</h1>
        <p className="text-sm text-gray-500 mt-1">
          Finds recognition messages that no longer fit their assigned category — signals of emerging
          behaviours the company hasn't formally named yet.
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
              <option key={f.path} value={f.path}>{f.filename} ({f.size_kb} KB)</option>
            ))}
          </select>
        </div>
        <div className="w-44">
          <label className="block text-xs font-medium text-gray-600 mb-1">
            Threshold: <strong>{threshold}</strong>
          </label>
          <input
            type="range" min={0.4} max={0.95} step={0.05}
            value={threshold}
            onChange={(e) => setThreshold(parseFloat(e.target.value))}
            className="w-full accent-indigo-600"
          />
          <div className="flex justify-between text-xs text-gray-400 mt-0.5">
            <span>Sensitive</span><span>Strict</span>
          </div>
        </div>
        <div className="w-32">
          <label className="block text-xs font-medium text-gray-600 mb-1">Clusters</label>
          <select
            className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
            value={nClusters}
            onChange={(e) => setNClusters(Number(e.target.value))}
          >
            {[2, 3, 4, 5, 6].map((n) => <option key={n} value={n}>{n}</option>)}
          </select>
        </div>
        <label className="flex items-center gap-2 text-sm text-gray-600 cursor-pointer">
          <input
            type="checkbox"
            checked={nameClusters}
            onChange={(e) => setNameClusters(e.target.checked)}
            className="accent-indigo-600"
          />
          Name clusters (uses LLM)
        </label>
        <button
          type="button" onClick={run}
          disabled={!selectedFile || loading}
          className="px-5 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
        >
          {loading ? "Detecting…" : "Run Detection"}
        </button>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-sm text-red-700">{error}</div>
      )}

      {result && (
        <>
          {/* Summary cards */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-white rounded-xl border border-gray-200 p-4">
              <p className="text-xs text-gray-500 mb-1">Messages Analysed</p>
              <p className="text-2xl font-bold text-gray-900">{result.total_messages.toLocaleString()}</p>
            </div>
            <div className="bg-white rounded-xl border border-gray-200 p-4">
              <p className="text-xs text-gray-500 mb-1">Drifting Messages</p>
              <p className="text-2xl font-bold text-amber-600">{result.drifting_count.toLocaleString()}</p>
              <p className="text-xs text-gray-400">{result.pct_drifting}% of total</p>
            </div>
            <div className="bg-white rounded-xl border border-gray-200 p-4">
              <p className="text-xs text-gray-500 mb-1">Avg Drift Score</p>
              <p className="text-2xl font-bold text-gray-900">{result.avg_drift_score.toFixed(3)}</p>
              <p className="text-xs text-gray-400">threshold: {result.threshold_used}</p>
            </div>
            <div className="bg-white rounded-xl border border-gray-200 p-4">
              <p className="text-xs text-gray-500 mb-1">Emerging Theme Clusters</p>
              <p className="text-2xl font-bold text-indigo-600">{result.clusters.length}</p>
              <p className="text-xs text-gray-400">potential new categories</p>
            </div>
          </div>

          {/* Tabs */}
          <div className="flex gap-1 bg-gray-100 rounded-xl p-1 w-fit">
            {tabs.map((t) => (
              <button
                key={t.id} type="button"
                onClick={() => setActiveTab(t.id)}
                className={`px-4 py-1.5 rounded-lg text-sm font-medium transition-colors ${
                  activeTab === t.id
                    ? "bg-white text-indigo-700 shadow-sm"
                    : "text-gray-500 hover:text-gray-700"
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          {/* Tab: Drift Timeline */}
          {activeTab === "timeline" && result.timeline.length > 0 && (
            <div className="space-y-4">
              <div className="bg-white rounded-xl border border-gray-200 p-5">
                <h2 className="text-sm font-semibold text-gray-700 mb-4">Monthly Drift Score Over Time</h2>
                <ResponsiveContainer width="100%" height={260}>
                  <LineChart data={result.timeline}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="month" tick={{ fontSize: 10 }} angle={-30} textAnchor="end" height={45} />
                    <YAxis yAxisId="left" domain={[0, 1]} tick={{ fontSize: 11 }} />
                    <YAxis yAxisId="right" orientation="right" domain={[0, 100]} tick={{ fontSize: 11 }} tickFormatter={(v) => `${v}%`} />
                    <Tooltip
                      formatter={(v: any, name: any) => [
                        name === "avg_drift" ? Number(v).toFixed(3) : `${Number(v).toFixed(1)}%`,
                        name === "avg_drift" ? "Avg Drift Score" : "% Drifting",
                      ]}
                    />
                    <Legend formatter={(v) => v === "avg_drift" ? "Avg Drift Score" : "% Drifting"} />
                    <Line yAxisId="left" type="monotone" dataKey="avg_drift" stroke="#6366f1" strokeWidth={2} dot={false} />
                    <Line yAxisId="right" type="monotone" dataKey="pct_drifting" stroke="#f59e0b" strokeWidth={2} dot={false} strokeDasharray="5 5" />
                  </LineChart>
                </ResponsiveContainer>
              </div>
              <p className="text-xs text-gray-400">
                Rising drift score over time = your taxonomy is becoming misaligned with how people are actually recognising each other. Time to update.
              </p>
            </div>
          )}

          {/* Tab: By Category */}
          {activeTab === "categories" && (
            <div className="bg-white rounded-xl border border-gray-200 p-5">
              <h2 className="text-sm font-semibold text-gray-700 mb-4">Drift by Taxonomy Category (% of messages drifting away from their assigned category)</h2>
              <ResponsiveContainer width="100%" height={320}>
                <BarChart data={result.by_category} layout="vertical" margin={{ left: 20, right: 50 }}>
                  <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                  <XAxis type="number" domain={[0, 100]} tickFormatter={(v) => `${v}%`} tick={{ fontSize: 11 }} />
                  <YAxis type="category" dataKey="category" width={190} tick={{ fontSize: 11 }} />
                  <Tooltip
                    formatter={(v: any, name: any) => [
                      name === "pct_drifting" ? `${v}%` : v,
                      name === "pct_drifting" ? "% Drifting" : name,
                    ]}
                  />
                  <Bar dataKey="pct_drifting" name="pct_drifting" fill="#f59e0b" radius={[0, 4, 4, 0]}
                    label={{ position: "right", fontSize: 10, formatter: (v: any) => `${v}%` }}
                  />
                </BarChart>
              </ResponsiveContainer>
              <p className="text-xs text-gray-400 mt-3">
                High drift in a category = messages have evolved beyond that category's definition. Consider splitting or renaming it.
              </p>
            </div>
          )}

          {/* Tab: Emerging Theme Clusters */}
          {activeTab === "clusters" && (
            <div className="space-y-4">
              {result.clusters.length === 0 ? (
                <p className="text-sm text-gray-500">No drifting messages found at the current threshold. Try lowering it.</p>
              ) : (
                result.clusters.map((cluster) => (
                  <div
                    key={cluster.cluster_id}
                    className={`bg-white rounded-xl border p-5 cursor-pointer transition-colors ${
                      selectedCluster?.cluster_id === cluster.cluster_id
                        ? "border-indigo-400"
                        : "border-gray-200 hover:border-indigo-200"
                    }`}
                    onClick={() => {
                      setSelectedCluster(
                        selectedCluster?.cluster_id === cluster.cluster_id ? null : cluster
                      );
                      if (selectedCluster?.cluster_id !== cluster.cluster_id) setActiveTab("messages");
                    }}
                  >
                    <div className="flex items-start justify-between mb-3">
                      <div className="flex items-center gap-3">
                        <span
                          className="w-4 h-4 rounded-full flex-shrink-0 mt-0.5"
                          style={{ background: CLUSTER_COLOURS[cluster.cluster_id % CLUSTER_COLOURS.length] }}
                        />
                        <div>
                          <h3 className="font-semibold text-gray-900">
                            {cluster.suggested_name
                              ? `"${cluster.suggested_name}"`
                              : `Emerging Theme ${cluster.cluster_id + 1}`}
                          </h3>
                          <p className="text-xs text-gray-400">
                            {cluster.size} drifting messages · avg drift {cluster.avg_drift_score.toFixed(3)}
                          </p>
                        </div>
                      </div>
                      <span className="text-xs text-indigo-600 font-medium">View messages →</span>
                    </div>

                    {/* Top terms */}
                    <div className="mb-3">
                      <p className="text-xs text-gray-500 mb-1.5">Key terms:</p>
                      <div className="flex flex-wrap gap-1.5">
                        {cluster.top_terms.map((t) => (
                          <span key={t} className="bg-indigo-50 text-indigo-700 text-xs px-2 py-0.5 rounded-full">{t}</span>
                        ))}
                      </div>
                    </div>

                    {/* Source categories */}
                    <div className="mb-3">
                      <p className="text-xs text-gray-500 mb-1.5">Currently filed under:</p>
                      <div className="flex flex-wrap gap-1.5">
                        {Object.entries(cluster.source_categories).map(([cat, cnt]) => (
                          <span key={cat} className="bg-amber-50 text-amber-700 text-xs px-2 py-0.5 rounded-full">
                            {cat} ({cnt})
                          </span>
                        ))}
                      </div>
                    </div>

                    {/* Sample messages */}
                    <div className="space-y-1.5">
                      {cluster.sample_messages.map((msg, i) => (
                        <p key={i} className="text-xs text-gray-500 italic border-l-2 border-indigo-200 pl-2">
                          "{msg.slice(0, 120)}{msg.length > 120 ? "…" : ""}"
                        </p>
                      ))}
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {/* Tab: Drifting Messages */}
          {activeTab === "messages" && (
            <div className="space-y-3">
              {selectedCluster != null && (
                <div className="bg-indigo-50 border border-indigo-200 rounded-lg p-3 text-sm text-indigo-800 flex justify-between items-center">
                  <span>Filtered to Cluster {selectedCluster.cluster_id + 1}
                    {selectedCluster.suggested_name ? ` — "${selectedCluster.suggested_name}"` : ""}
                    {" "}({displayedMessages.length} messages)
                  </span>
                  <button type="button" onClick={() => setSelectedCluster(null)} className="text-indigo-600 hover:text-indigo-800 text-xs">
                    Clear filter
                  </button>
                </div>
              )}
              <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
                <table className="w-full text-sm">
                  <thead className="bg-gray-50 text-xs text-gray-500 uppercase">
                    <tr>
                      <th className="px-4 py-3 text-left">Message</th>
                      <th className="px-4 py-3 text-left">Filed As</th>
                      <th className="px-4 py-3 text-center">Drift</th>
                      <th className="px-4 py-3 text-center">Cluster</th>
                      <th className="px-4 py-3 text-right">Date</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-100">
                    {displayedMessages.map((msg: DriftMessage, i: number) => (
                      <tr key={i} className="hover:bg-gray-50">
                        <td className="px-4 py-3 text-gray-700 max-w-sm">
                          <p className="line-clamp-2 text-xs">{msg.message}</p>
                          {msg.rec_name && <p className="text-xs text-gray-400 mt-0.5">→ {msg.rec_name}</p>}
                        </td>
                        <td className="px-4 py-3">
                          <span className="text-xs bg-gray-100 text-gray-600 px-2 py-0.5 rounded-full">
                            {msg.category_name}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-center">
                          <DriftBadge score={msg.drift_score} />
                        </td>
                        <td className="px-4 py-3 text-center">
                          <span
                            className="inline-block w-3 h-3 rounded-full"
                            style={{ background: CLUSTER_COLOURS[msg.cluster_id % CLUSTER_COLOURS.length] }}
                            title={`Cluster ${msg.cluster_id + 1}`}
                          />
                        </td>
                        <td className="px-4 py-3 text-right text-xs text-gray-400">{msg.award_date}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
