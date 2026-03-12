import { useEffect, useState } from "react";
import {
  RadarChart, Radar, PolarGrid, PolarAngleAxis,
  ResponsiveContainer, Legend, BarChart, Bar,
  XAxis, YAxis, CartesianGrid, Tooltip,
  LineChart, Line,
} from "recharts";
import { listManagerFiles, getLeaderboard, getCoachingTimeline } from "../api/managers";
import type { ManagerRow, LeaderboardResult, CoachingManager, CoachingTimelineResult } from "../api/managers";

const MEDALS: Record<number, string> = { 1: "🥇", 2: "🥈", 3: "🥉" };

function ScoreRing({ score, size = 56 }: { score: number; size?: number }) {
  const r = (size - 8) / 2;
  const circ = 2 * Math.PI * r;
  const fill = circ * (score / 100);
  const colour = score >= 70 ? "#10b981" : score >= 45 ? "#f59e0b" : "#ef4444";
  return (
    <svg width={size} height={size}>
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#e5e7eb" strokeWidth={6} />
      <circle
        cx={size / 2} cy={size / 2} r={r} fill="none"
        stroke={colour} strokeWidth={6}
        strokeDasharray={`${fill} ${circ}`}
        strokeLinecap="round"
        transform={`rotate(-90 ${size / 2} ${size / 2})`}
      />
      <text x="50%" y="50%" textAnchor="middle" dominantBaseline="central"
        fontSize={13} fontWeight="bold" fill={colour}>
        {score.toFixed(0)}
      </text>
    </svg>
  );
}

function radarData(mgr: ManagerRow, avg: LeaderboardResult["company_avg"]) {
  const avgSpec = avg.avg_specificity * 100;
  const avgDiversity = (avg.avg_category_diversity / 8) * 100; // 8 max categories
  return [
    { dim: "Frequency",    manager: mgr.score_frequency,   average: 50 },
    { dim: "Specificity",  manager: mgr.score_specificity, average: avgSpec },
    { dim: "Diversity",    manager: mgr.score_diversity,   average: avgDiversity },
    { dim: "Recency",      manager: mgr.score_recency,     average: 50 },
  ];
}

export default function ManagerLeaderboard() {
  const [files, setFiles] = useState<{ filename: string; path: string; size_kb: number }[]>([]);
  const [selectedFile, setSelectedFile] = useState("");
  const [result, setResult] = useState<LeaderboardResult | null>(null);
  const [coaching, setCoaching] = useState<CoachingTimelineResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState<ManagerRow | null>(null);
  const [filterBU, setFilterBU] = useState("");
  const [sortKey, setSortKey] = useState<keyof ManagerRow>("composite_score");
  const [pageTab, setPageTab] = useState<"leaderboard" | "coaching">("leaderboard");
  const [coachingMgr, setCoachingMgr] = useState<CoachingManager | null>(null);

  useEffect(() => {
    listManagerFiles().then(setFiles).catch(() => {});
  }, []);

  async function load() {
    if (!selectedFile) return;
    setLoading(true);
    setError("");
    setSelected(null);
    setCoaching(null);
    try {
      const [lb, ct] = await Promise.all([
        getLeaderboard(selectedFile),
        getCoachingTimeline(selectedFile),
      ]);
      setResult(lb);
      setCoaching(ct);
      if (ct.managers.length) setCoachingMgr(ct.managers[0]);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  const bus = result
    ? [...new Set(result.managers.map((m) => m.business_unit).filter(Boolean))]
    : [];

  const displayed = result
    ? result.managers
        .filter((m) => !filterBU || m.business_unit === filterBU)
        .sort((a, b) => {
          const av = a[sortKey] as number;
          const bv = b[sortKey] as number;
          return bv - av;
        })
    : [];

  // Bar chart data — top 15 by composite
  const barData = displayed.slice(0, 15).map((m) => ({
    name: m.nom_name.split(" ")[0],
    fullName: m.nom_name,
    Frequency: m.score_frequency,
    Specificity: m.score_specificity,
    Diversity: m.score_diversity,
    Recency: m.score_recency,
  }));

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Manager Effectiveness</h1>
        <p className="text-sm text-gray-500 mt-1">
          Ranks managers on frequency, message quality, category breadth, and recency of recognition given.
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
        <button
          type="button" onClick={load}
          disabled={!selectedFile || loading}
          className="px-5 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
        >
          {loading ? "Scoring…" : "Load Leaderboard"}
        </button>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-sm text-red-700">{error}</div>
      )}

      {/* Page-level tab switcher */}
      {(result || coaching) && (
        <div className="flex gap-1 bg-gray-100 p-1 rounded-lg w-fit">
          {(["leaderboard", "coaching"] as const).map((t) => (
            <button
              key={t}
              onClick={() => setPageTab(t)}
              className={`px-4 py-1.5 text-sm font-medium rounded-md transition-colors ${
                pageTab === t ? "bg-white shadow text-gray-900" : "text-gray-500 hover:text-gray-700"
              }`}
            >
              {t === "leaderboard" ? "Leaderboard" : "Coaching Timeline"}
            </button>
          ))}
        </div>
      )}

      {result && pageTab === "leaderboard" && (
        <>
          {/* Summary cards */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-white rounded-xl border border-gray-200 p-4">
              <p className="text-xs text-gray-500 mb-1">Managers Scored</p>
              <p className="text-2xl font-bold text-gray-900">{result.stats.total_managers}</p>
            </div>
            <div className="bg-white rounded-xl border border-gray-200 p-4">
              <p className="text-xs text-gray-500 mb-1">Avg Score</p>
              <p className="text-2xl font-bold text-gray-900">{result.company_avg.avg_composite_score}</p>
              <p className="text-xs text-gray-400">out of 100</p>
            </div>
            <div className="bg-white rounded-xl border border-gray-200 p-4">
              <p className="text-xs text-gray-500 mb-1">Blind Spot Alerts</p>
              <p className="text-2xl font-bold text-amber-600">{result.stats.blind_spot_count}</p>
              <p className="text-xs text-gray-400">≥70% in one category</p>
            </div>
            <div className="bg-white rounded-xl border border-gray-200 p-4">
              <p className="text-xs text-gray-500 mb-1">Inactive (&gt;90 days)</p>
              <p className="text-2xl font-bold text-red-500">{result.stats.never_nominated_recently}</p>
              <p className="text-xs text-gray-400">no recognition given recently</p>
            </div>
          </div>

          {/* Stacked bar — top 15 */}
          <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h2 className="text-sm font-semibold text-gray-700 mb-4">Score Breakdown — Top 15 Managers</h2>
            <ResponsiveContainer width="100%" height={260}>
              <BarChart data={barData} margin={{ bottom: 20 }}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} angle={-30} textAnchor="end" interval={0} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                <Tooltip
                  labelFormatter={(_, payload) => payload?.[0]?.payload?.fullName ?? ""}
                  formatter={(v: any, name: any) => [`${Number(v).toFixed(1)}`, name]}
                />
                <Legend />
                <Bar dataKey="Frequency"   stackId="a" fill="#6366f1" />
                <Bar dataKey="Specificity" stackId="a" fill="#10b981" />
                <Bar dataKey="Diversity"   stackId="a" fill="#f59e0b" />
                <Bar dataKey="Recency"     stackId="a" fill="#3b82f6" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>

          {/* Filters + table */}
          <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
            <div className="p-4 border-b border-gray-100 flex flex-wrap gap-3 items-center justify-between">
              <h2 className="text-sm font-semibold text-gray-700">Full Leaderboard</h2>
              <div className="flex gap-3">
                <select
                  className="border border-gray-300 rounded-lg px-2 py-1.5 text-xs"
                  value={filterBU}
                  onChange={(e) => setFilterBU(e.target.value)}
                >
                  <option value="">All BUs</option>
                  {bus.map((b) => <option key={b} value={b}>{b}</option>)}
                </select>
                <select
                  className="border border-gray-300 rounded-lg px-2 py-1.5 text-xs"
                  value={String(sortKey)}
                  onChange={(e) => setSortKey(e.target.value as keyof ManagerRow)}
                >
                  <option value="composite_score">Sort: Overall Score</option>
                  <option value="score_frequency">Sort: Frequency</option>
                  <option value="score_specificity">Sort: Specificity</option>
                  <option value="score_diversity">Sort: Diversity</option>
                  <option value="frequency">Sort: Awards Given</option>
                </select>
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-gray-50 text-xs text-gray-500 uppercase">
                  <tr>
                    <th className="px-4 py-3 text-left">Rank</th>
                    <th className="px-4 py-3 text-left">Manager</th>
                    <th className="px-4 py-3 text-left">Dept / BU</th>
                    <th className="px-4 py-3 text-center">Score</th>
                    <th className="px-4 py-3 text-right">Given</th>
                    <th className="px-4 py-3 text-right">Recipients</th>
                    <th className="px-4 py-3 text-right">Cat. Diversity</th>
                    <th className="px-4 py-3 text-right">Last Given</th>
                    <th className="px-4 py-3 text-center">Alert</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {displayed.map((m) => (
                    <tr
                      key={m.nom_name}
                      className={`cursor-pointer hover:bg-indigo-50 transition-colors ${selected?.nom_name === m.nom_name ? "bg-indigo-50" : ""}`}
                      onClick={() => setSelected(selected?.nom_name === m.nom_name ? null : m)}
                    >
                      <td className="px-4 py-3 font-bold text-gray-400 text-lg">
                        {MEDALS[m.rank] ?? `#${m.rank}`}
                      </td>
                      <td className="px-4 py-3 font-medium text-gray-900">{m.nom_name}</td>
                      <td className="px-4 py-3 text-gray-500 text-xs">
                        {m.department || "—"}<br />{m.business_unit || ""}
                      </td>
                      <td className="px-4 py-3 text-center">
                        <ScoreRing score={m.composite_score} size={48} />
                      </td>
                      <td className="px-4 py-3 text-right text-gray-600">{m.frequency}</td>
                      <td className="px-4 py-3 text-right text-gray-600">{m.unique_recipients}</td>
                      <td className="px-4 py-3 text-right text-gray-600">{m.category_diversity}</td>
                      <td className="px-4 py-3 text-right text-gray-500 text-xs">
                        {m.days_since_last_nomination != null
                          ? `${m.days_since_last_nomination}d ago`
                          : "—"}
                      </td>
                      <td className="px-4 py-3 text-center">
                        {m.blind_spot && (
                          <span title={m.blind_spot.message} className="text-amber-500 cursor-help text-base">⚡</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Selected manager detail */}
          {selected && (
            <div className="bg-white rounded-xl border border-indigo-200 p-5 space-y-4">
              <div className="flex items-start justify-between">
                <div>
                  <h2 className="text-lg font-bold text-gray-900">{selected.nom_name}</h2>
                  <p className="text-sm text-gray-500">{selected.department} · {selected.business_unit}</p>
                </div>
                <button
                  type="button"
                  onClick={() => setSelected(null)}
                  className="text-gray-400 hover:text-gray-600 text-xl"
                >×</button>
              </div>

              <div className="grid grid-cols-2 gap-6">
                {/* Radar chart */}
                <div>
                  <h3 className="text-xs font-semibold text-gray-500 uppercase mb-2">4-Dimension Profile vs Company Avg</h3>
                  <ResponsiveContainer width="100%" height={220}>
                    <RadarChart data={radarData(selected, result.company_avg)}>
                      <PolarGrid />
                      <PolarAngleAxis dataKey="dim" tick={{ fontSize: 12 }} />
                      <Radar name={selected.nom_name.split(" ")[0]} dataKey="manager" stroke="#6366f1" fill="#6366f1" fillOpacity={0.35} />
                      <Radar name="Avg" dataKey="average" stroke="#d1d5db" fill="#d1d5db" fillOpacity={0.2} />
                      <Legend />
                    </RadarChart>
                  </ResponsiveContainer>
                </div>

                {/* Stats */}
                <div className="space-y-3 text-sm">
                  <div className="grid grid-cols-2 gap-3">
                    {[
                      ["Awards Given", selected.frequency],
                      ["Unique Recipients", selected.unique_recipients],
                      ["Avg Msg Words", selected.avg_message_words.toFixed(0)],
                      ["Has Metrics %", `${selected.pct_with_numbers}%`],
                      ["Category Diversity", `${selected.category_diversity} cats`],
                      ["Last Given", selected.days_since_last_nomination != null ? `${selected.days_since_last_nomination}d ago` : "—"],
                    ].map(([label, val]) => (
                      <div key={String(label)} className="bg-gray-50 rounded-lg p-3">
                        <p className="text-xs text-gray-400">{label}</p>
                        <p className="font-semibold text-gray-900">{val}</p>
                      </div>
                    ))}
                  </div>

                  {/* Categories used */}
                  <div>
                    <p className="text-xs text-gray-500 mb-2">Categories recognised:</p>
                    <div className="flex flex-wrap gap-1.5">
                      {selected.categories_used.map((c) => (
                        <span key={c} className="bg-indigo-50 text-indigo-700 text-xs px-2 py-0.5 rounded-full">{c}</span>
                      ))}
                    </div>
                  </div>

                  {/* Blind spot */}
                  {selected.blind_spot && (
                    <div className="bg-amber-50 border border-amber-200 rounded-lg p-3 text-xs text-amber-800">
                      <strong>⚡ Blind Spot:</strong> {selected.blind_spot.message}
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}
        </>
      )}
      {coaching && pageTab === "coaching" && (
        <div className="space-y-5">
          {/* Manager selector + summary table */}
          <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
            <div className="p-4 border-b border-gray-100">
              <h2 className="text-sm font-semibold text-gray-700">All Managers — Coaching Overview</h2>
            </div>
            <div className="overflow-x-auto">
              <table className="min-w-full text-sm">
                <thead>
                  <tr className="bg-gray-50 text-left text-xs text-gray-500 uppercase">
                    <th className="px-3 py-2">Manager</th>
                    <th className="px-3 py-2">Department</th>
                    <th className="px-3 py-2 text-right">Latest Score</th>
                    <th className="px-3 py-2 text-right">3-Month Delta</th>
                    <th className="px-3 py-2">Trend</th>
                    <th className="px-3 py-2 text-right">Total Awards</th>
                    <th className="px-3 py-2"></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {coaching.managers.map((m) => {
                    const trendColour = m.trend === "improving" ? "text-green-600" : m.trend === "declining" ? "text-red-600" : "text-gray-500";
                    const trendArrow  = m.trend === "improving" ? "↑" : m.trend === "declining" ? "↓" : "→";
                    const deltaColour = (m.delta_3m ?? 0) >= 0 ? "text-green-600" : "text-red-600";
                    return (
                      <tr
                        key={m.manager_name}
                        onClick={() => setCoachingMgr(m)}
                        className={`hover:bg-gray-50 cursor-pointer ${coachingMgr?.manager_name === m.manager_name ? "bg-indigo-50" : ""}`}
                      >
                        <td className="px-3 py-2 font-medium">{m.manager_name}</td>
                        <td className="px-3 py-2 text-gray-500">{m.department}</td>
                        <td className="px-3 py-2 text-right font-semibold">{m.latest_score ?? "—"}</td>
                        <td className={`px-3 py-2 text-right font-semibold ${deltaColour}`}>
                          {m.delta_3m !== null ? `${m.delta_3m >= 0 ? "+" : ""}${m.delta_3m}` : "—"}
                        </td>
                        <td className={`px-3 py-2 font-semibold ${trendColour}`}>{trendArrow} {m.trend}</td>
                        <td className="px-3 py-2 text-right">{m.total_awards}</td>
                        <td className="px-3 py-2 text-right">
                          <span className="text-xs text-indigo-600 hover:underline">View chart</span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          {/* Individual coaching chart */}
          {coachingMgr && (() => {
            const chartData = coachingMgr.months
              .filter((m) => m.composite_score !== null)
              .map((m) => ({
                month:     m.month,
                score:     m.composite_score,
                spec:      m.avg_specificity !== null ? +(m.avg_specificity * 100).toFixed(1) : null,
                awards:    m.awards_given,
                diversity: m.category_diversity,
              }));
            const trendColour = coachingMgr.trend === "improving" ? "text-green-600 bg-green-50 border-green-200" : coachingMgr.trend === "declining" ? "text-red-600 bg-red-50 border-red-200" : "text-gray-600 bg-gray-50 border-gray-200";
            const trendArrow  = coachingMgr.trend === "improving" ? "↑" : coachingMgr.trend === "declining" ? "↓" : "→";
            return (
              <div className="bg-white rounded-xl border border-gray-200 p-5 space-y-4">
                <div className="flex items-start justify-between flex-wrap gap-3">
                  <div>
                    <h2 className="text-base font-semibold text-gray-900">{coachingMgr.manager_name}</h2>
                    <p className="text-sm text-gray-500">{coachingMgr.department} · {coachingMgr.business_unit}</p>
                  </div>
                  <div className="flex items-center gap-3">
                    {coachingMgr.delta_3m !== null && (
                      <div className="text-center">
                        <p className="text-xs text-gray-500">3-Month Change</p>
                        <p className={`text-xl font-bold ${(coachingMgr.delta_3m ?? 0) >= 0 ? "text-green-600" : "text-red-600"}`}>
                          {coachingMgr.delta_3m >= 0 ? "+" : ""}{coachingMgr.delta_3m} pts
                        </p>
                      </div>
                    )}
                    <span className={`text-sm font-semibold px-3 py-1 rounded-full border ${trendColour}`}>
                      {trendArrow} {coachingMgr.trend}
                    </span>
                  </div>
                </div>

                <div className="grid grid-cols-3 gap-3 text-center text-xs">
                  <div className="bg-gray-50 rounded-lg p-2">
                    <p className="text-gray-500">Latest Score</p>
                    <p className="text-lg font-bold text-gray-900">{coachingMgr.latest_score ?? "—"}</p>
                  </div>
                  <div className="bg-gray-50 rounded-lg p-2">
                    <p className="text-gray-500">Best Month</p>
                    <p className="font-semibold text-green-700">{coachingMgr.best_month ?? "—"}</p>
                  </div>
                  <div className="bg-gray-50 rounded-lg p-2">
                    <p className="text-gray-500">Worst Month</p>
                    <p className="font-semibold text-red-600">{coachingMgr.worst_month ?? "—"}</p>
                  </div>
                </div>

                {/* Composite score over time */}
                <div>
                  <p className="text-xs font-medium text-gray-600 mb-2">Composite Score Over Time</p>
                  <ResponsiveContainer width="100%" height={220}>
                    <LineChart data={chartData} margin={{ left: 10, right: 10 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                      <XAxis dataKey="month" tick={{ fontSize: 9 }} interval="preserveStartEnd" />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 10 }} />
                      <Tooltip
                        formatter={(v: any, name: any) => [
                          name === "score" ? `${v} / 100` : name === "spec" ? `${v}%` : v,
                          name === "score" ? "Composite Score" : name === "spec" ? "Specificity" : "Awards Given",
                        ]}
                      />
                      <Line type="monotone" dataKey="score" stroke="#6366f1" strokeWidth={2.5} dot={{ r: 3 }} name="score" connectNulls />
                      <Line type="monotone" dataKey="spec"  stroke="#10b981" strokeWidth={1.5} dot={false} strokeDasharray="4 2" name="spec" connectNulls />
                    </LineChart>
                  </ResponsiveContainer>
                  <div className="flex gap-4 mt-1 text-xs text-gray-400 justify-center">
                    <span className="flex items-center gap-1"><span className="w-4 h-0.5 bg-indigo-500 inline-block" /> Composite Score</span>
                    <span className="flex items-center gap-1"><span className="w-4 h-0.5 bg-green-500 inline-block border-dashed" /> Specificity %</span>
                  </div>
                </div>

                {/* Awards per month bar */}
                <div>
                  <p className="text-xs font-medium text-gray-600 mb-2">Awards Given Per Month</p>
                  <ResponsiveContainer width="100%" height={100}>
                    <BarChart data={chartData} margin={{ left: 10, right: 10 }}>
                      <XAxis dataKey="month" tick={{ fontSize: 9 }} interval="preserveStartEnd" />
                      <YAxis tick={{ fontSize: 9 }} />
                      <Tooltip formatter={(v: any) => [v, "Awards Given"]} />
                      <Bar dataKey="awards" fill="#6366f1" radius={[2, 2, 0, 0]} name="awards" />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
            );
          })()}
        </div>
      )}
    </div>
  );
}
