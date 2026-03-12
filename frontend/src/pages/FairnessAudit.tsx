import { useEffect, useState } from "react";
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, RadarChart, Radar, PolarGrid,
  PolarAngleAxis, Legend,
} from "recharts";
import { listFairnessFiles, runAudit } from "../api/fairness";
import type { AuditResult, GroupStats } from "../api/fairness";

const GROUP_OPTIONS = [
  { value: "rec_department_name", label: "Recipient Department" },
  { value: "rec_business_unit_name", label: "Recipient Business Unit" },
  { value: "nom_department_name", label: "Nominator Department" },
  { value: "nom_business_unit_name", label: "Nominator Business Unit" },
  { value: "gender", label: "Gender (requires HR file)" },
  { value: "ethnicity", label: "Ethnicity (requires HR file)" },
];

// Colour scale: green (high specificity) → red (low)
function specificityColour(score: number): string {
  if (score >= 0.6) return "#10b981";
  if (score >= 0.4) return "#f59e0b";
  return "#ef4444";
}

function ScoreBar({ value, max = 1, colour }: { value: number; max?: number; colour: string }) {
  const pct = Math.min(100, (value / max) * 100);
  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 h-2 bg-gray-100 rounded-full overflow-hidden">
        <div className="h-full rounded-full" style={{ width: `${pct}%`, background: colour }} />
      </div>
      <span className="text-xs text-gray-600 w-10 text-right">{value.toFixed(2)}</span>
    </div>
  );
}

function WordCloud({ words }: { words: { word: string; count: number }[] }) {
  if (!words.length) return <p className="text-xs text-gray-400">No data</p>;
  const max = words[0].count;
  return (
    <div className="flex flex-wrap gap-2">
      {words.map(({ word, count }) => {
        const size = 11 + Math.round((count / max) * 10);
        const opacity = 0.5 + (count / max) * 0.5;
        return (
          <span
            key={word}
            className="text-indigo-700 font-medium"
            style={{ fontSize: size, opacity }}
          >
            {word}
          </span>
        );
      })}
    </div>
  );
}

export default function FairnessAudit() {
  const [files, setFiles] = useState<{ filename: string; path: string; size_kb: number }[]>([]);
  const [hrFiles, setHrFiles] = useState<{ filename: string; path: string; size_kb: number }[]>([]);
  const [selectedFile, setSelectedFile] = useState("");
  const [hrFile, setHrFile] = useState("");
  const [groupBy, setGroupBy] = useState("rec_department_name");
  const [result, setResult] = useState<AuditResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [selectedGroup, setSelectedGroup] = useState<GroupStats | null>(null);

  useEffect(() => {
    listFairnessFiles()
      .then((d) => {
        setFiles(d.annotated);
        setHrFiles(d.hr_files);
        if (d.hr_files.length) setHrFile(d.hr_files[0].path);
      })
      .catch(() => {});
  }, []);

  async function runAnalysis() {
    if (!selectedFile) return;
    setLoading(true);
    setError("");
    setSelectedGroup(null);
    try {
      const needsHr = groupBy === "gender" || groupBy === "ethnicity";
      const data = await runAudit(selectedFile, groupBy, needsHr ? hrFile : undefined);
      setResult(data);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  // Radar data for selected group vs average
  function radarData(group: GroupStats, result: AuditResult) {
    const avg = result.by_group;
    const avgSpec = avg.reduce((s, g) => s + g.avg_specificity_score, 0) / avg.length;
    const avgWords = avg.reduce((s, g) => s + g.avg_word_count, 0) / avg.length;
    const avgNumbers = avg.reduce((s, g) => s + g.pct_with_numbers, 0) / avg.length;
    const avgVerbs = avg.reduce((s, g) => s + g.avg_action_verbs, 0) / avg.length;
    const maxDiversity = Math.max(...avg.map((g) => g.category_diversity), 1);
    return [
      { metric: "Specificity", group: +(group.avg_specificity_score * 100).toFixed(1), average: +(avgSpec * 100).toFixed(1) },
      { metric: "Avg Words", group: +group.avg_word_count.toFixed(1), average: +avgWords.toFixed(1) },
      { metric: "Has Numbers %", group: group.pct_with_numbers, average: +avgNumbers.toFixed(1) },
      { metric: "Action Verbs", group: +(group.avg_action_verbs * 10).toFixed(1), average: +(avgVerbs * 10).toFixed(1) },
      { metric: "Cat. Diversity", group: +(group.category_diversity / maxDiversity * 100).toFixed(1), average: 50 },
    ];
  }

  const chartData = result?.by_group.map((g) => ({
    name: g.group.length > 18 ? g.group.slice(0, 18) + "…" : g.group,
    fullName: g.group,
    specificity: +(g.avg_specificity_score * 100).toFixed(1),
    words: g.avg_word_count,
    numbers: g.pct_with_numbers,
    verbs: +(g.avg_action_verbs * 10).toFixed(1),
    cliche: g.pct_with_cliche,
  })) ?? [];

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Language Fairness Audit</h1>
        <p className="text-sm text-gray-500 mt-1">
          Are some teams receiving vague recognition while others get specific, measurable praise? Find out.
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
        <div className="w-64">
          <label className="block text-xs font-medium text-gray-600 mb-1">Group By</label>
          <select
            className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
            value={groupBy}
            onChange={(e) => setGroupBy(e.target.value)}
          >
            {GROUP_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </select>
        </div>
        {(groupBy === "gender" || groupBy === "ethnicity") && (
          <div className="flex-1 min-w-48">
            <label className="block text-xs font-medium text-gray-600 mb-1">HR Employees File</label>
            <select
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
              value={hrFile}
              onChange={(e) => setHrFile(e.target.value)}
            >
              <option value="">Select hr_employees.csv…</option>
              {hrFiles.map((f) => (
                <option key={f.path} value={f.path}>{f.filename} ({f.size_kb} KB)</option>
              ))}
            </select>
          </div>
        )}
        <button
          type="button"
          onClick={runAnalysis}
          disabled={!selectedFile || loading}
          className="px-5 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
        >
          {loading ? "Analysing…" : "Run Audit"}
        </button>
      </div>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-sm text-red-700">{error}</div>
      )}

      {result && (
        <>
          {/* Overall summary cards */}
          <div className="grid grid-cols-3 gap-4">
            <div className="bg-white rounded-xl border border-gray-200 p-4">
              <p className="text-xs text-gray-500 mb-1">Overall Specificity Score</p>
              <p className="text-3xl font-bold" style={{ color: specificityColour(result.overall_avg_specificity) }}>
                {(result.overall_avg_specificity * 100).toFixed(0)}
                <span className="text-base font-normal text-gray-400">/100</span>
              </p>
              <p className="text-xs text-gray-400 mt-1">Average across all {result.total_awards.toLocaleString()} awards</p>
            </div>
            <div className="bg-white rounded-xl border border-gray-200 p-4">
              <p className="text-xs text-gray-500 mb-1">Awards with Metrics/Numbers</p>
              <p className="text-3xl font-bold text-gray-900">
                {result.overall_pct_with_numbers}
                <span className="text-base font-normal text-gray-400">%</span>
              </p>
              <p className="text-xs text-gray-400 mt-1">Contain "$", "%" or quantified results</p>
            </div>
            <div className="bg-white rounded-xl border border-gray-200 p-4">
              <p className="text-xs text-gray-500 mb-1">Avg Message Length</p>
              <p className="text-3xl font-bold text-gray-900">
                {result.overall_avg_word_count.toFixed(0)}
                <span className="text-base font-normal text-gray-400"> words</span>
              </p>
            </div>
          </div>

          {/* Fairness gap alerts */}
          {result.fairness_gaps.length > 0 && (
            <div className="space-y-2">
              <h2 className="text-sm font-semibold text-gray-700">⚠️ Fairness Gaps Detected</h2>
              {result.fairness_gaps.map((gap) => (
                <div key={gap.group} className="bg-amber-50 border border-amber-200 rounded-lg p-3 text-sm text-amber-800">
                  <strong>{gap.group}</strong> — specificity score {(gap.avg_specificity_score * 100).toFixed(0)}/100
                  {" "}(z={gap.z_score}) · {gap.signal}
                </div>
              ))}
            </div>
          )}

          {/* Specificity by group bar chart */}
          <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h2 className="text-sm font-semibold text-gray-700 mb-4">Specificity Score by Group (higher = more specific, measurable recognition)</h2>
            <ResponsiveContainer width="100%" height={280}>
              <BarChart data={chartData} layout="vertical" margin={{ left: 20, right: 30 }}>
                <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                <XAxis type="number" domain={[0, 100]} tickFormatter={(v) => `${v}`} tick={{ fontSize: 11 }} />
                <YAxis type="category" dataKey="name" width={140} tick={{ fontSize: 11 }} />
                <Tooltip
                  formatter={(v, name) => [`${v}`, name === "specificity" ? "Specificity (0–100)" : name]}
                  labelFormatter={(label, payload) => payload?.[0]?.payload?.fullName ?? label}
                />
                <Bar dataKey="specificity" name="Specificity Score" radius={[0, 4, 4, 0]}
                  fill="#6366f1"
                  label={{ position: "right", fontSize: 10, formatter: (v: any) => `${v}` }}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>

          {/* Side-by-side metrics */}
          <div className="grid grid-cols-2 gap-4">
            <div className="bg-white rounded-xl border border-gray-200 p-5">
              <h2 className="text-sm font-semibold text-gray-700 mb-4">% Awards Containing Numbers / Metrics</h2>
              <ResponsiveContainer width="100%" height={220}>
                <BarChart data={chartData} layout="vertical" margin={{ left: 20, right: 30 }}>
                  <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                  <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 10 }} />
                  <YAxis type="category" dataKey="name" width={120} tick={{ fontSize: 10 }} />
                  <Tooltip formatter={(v) => [`${v}%`, "Has numbers"]} labelFormatter={(label, payload) => payload?.[0]?.payload?.fullName ?? label} />
                  <Bar dataKey="numbers" fill="#10b981" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <div className="bg-white rounded-xl border border-gray-200 p-5">
              <h2 className="text-sm font-semibold text-gray-700 mb-4">% Awards Using Cliché Phrases</h2>
              <ResponsiveContainer width="100%" height={220}>
                <BarChart data={chartData} layout="vertical" margin={{ left: 20, right: 30 }}>
                  <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                  <XAxis type="number" domain={[0, 100]} tick={{ fontSize: 10 }} />
                  <YAxis type="category" dataKey="name" width={120} tick={{ fontSize: 10 }} />
                  <Tooltip formatter={(v) => [`${v}%`, "Cliché phrases"]} labelFormatter={(label, payload) => payload?.[0]?.payload?.fullName ?? label} />
                  <Bar dataKey="cliche" fill="#f59e0b" radius={[0, 4, 4, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Per-group detail table */}
          <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
            <div className="p-4 border-b border-gray-100">
              <h2 className="text-sm font-semibold text-gray-700">Detailed Breakdown — click a row to inspect</h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-gray-50 text-xs text-gray-500 uppercase">
                  <tr>
                    <th className="px-4 py-3 text-left">Group</th>
                    <th className="px-4 py-3 text-right">Awards</th>
                    <th className="px-4 py-3 text-left w-40">Specificity</th>
                    <th className="px-4 py-3 text-right">Avg Words</th>
                    <th className="px-4 py-3 text-right">Has Numbers</th>
                    <th className="px-4 py-3 text-right">Clichés</th>
                    <th className="px-4 py-3 text-right">Cat. Diversity</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {result.by_group.map((g) => (
                    <tr
                      key={g.group}
                      className={`cursor-pointer hover:bg-indigo-50 transition-colors ${selectedGroup?.group === g.group ? "bg-indigo-50" : ""}`}
                      onClick={() => setSelectedGroup(selectedGroup?.group === g.group ? null : g)}
                    >
                      <td className="px-4 py-3 font-medium text-gray-900">{g.group}</td>
                      <td className="px-4 py-3 text-right text-gray-600">{g.award_count}</td>
                      <td className="px-4 py-3 w-40">
                        <ScoreBar value={g.avg_specificity_score} colour={specificityColour(g.avg_specificity_score)} />
                      </td>
                      <td className="px-4 py-3 text-right text-gray-600">{g.avg_word_count.toFixed(0)}</td>
                      <td className="px-4 py-3 text-right text-gray-600">{g.pct_with_numbers}%</td>
                      <td className="px-4 py-3 text-right text-gray-600">{g.pct_with_cliche}%</td>
                      <td className="px-4 py-3 text-right text-gray-600">{g.category_diversity}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Expanded group panel */}
          {selectedGroup && (
            <div className="bg-white rounded-xl border border-indigo-200 p-5 space-y-4">
              <h2 className="text-base font-bold text-gray-900">{selectedGroup.group} — Deep Dive</h2>
              <div className="grid grid-cols-2 gap-6">
                <div>
                  <h3 className="text-xs font-semibold text-gray-500 uppercase mb-3">Language Metrics vs Average</h3>
                  <ResponsiveContainer width="100%" height={220}>
                    <RadarChart data={radarData(selectedGroup, result)}>
                      <PolarGrid />
                      <PolarAngleAxis dataKey="metric" tick={{ fontSize: 11 }} />
                      <Radar name={selectedGroup.group} dataKey="group" stroke="#6366f1" fill="#6366f1" fillOpacity={0.3} />
                      <Radar name="Company Avg" dataKey="average" stroke="#d1d5db" fill="#d1d5db" fillOpacity={0.2} />
                      <Legend />
                    </RadarChart>
                  </ResponsiveContainer>
                </div>
                <div className="space-y-3">
                  <div>
                    <h3 className="text-xs font-semibold text-gray-500 uppercase mb-2">Top Words Used</h3>
                    <WordCloud words={selectedGroup.top_words} />
                  </div>
                  <div>
                    <h3 className="text-xs font-semibold text-gray-500 uppercase mb-2">Top Categories</h3>
                    <div className="flex flex-wrap gap-2">
                      {selectedGroup.top_categories.map((c) => (
                        <span key={c} className="bg-indigo-50 text-indigo-700 text-xs px-2 py-1 rounded-full">{c}</span>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Top action verbs overall */}
          <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h2 className="text-sm font-semibold text-gray-700 mb-3">Top Action Verbs Across All Recognition Messages</h2>
            <WordCloud words={result.top_action_verbs_overall} />
          </div>
        </>
      )}
    </div>
  );
}
