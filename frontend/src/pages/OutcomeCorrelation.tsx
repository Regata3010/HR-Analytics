import { useEffect, useState } from "react";
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Cell,
} from "recharts";
import { listOutcomeFiles, runCorrelation, getRetentionRadar } from "../api/outcomes";
import type { CorrelationResult, RetentionRadarResult, RadarRow, InsightCard } from "../api/outcomes";

function riskColour(pct: number): string {
  if (pct >= 70) return "#ef4444";
  if (pct >= 50) return "#f97316";
  return "#f59e0b";
}

function riskBg(level: string): string {
  if (level === "Critical") return "bg-red-50 border-red-200 text-red-800";
  if (level === "High") return "bg-orange-50 border-orange-200 text-orange-800";
  return "bg-amber-50 border-amber-200 text-amber-800";
}

function cleanFeatureName(f: string): string {
  return f.replace(/^cat_/, "").replace(/_/g, " ").replace(/\band\b/g, "&").replace(/\b\w/g, (c) => c.toUpperCase());
}

function MultiplierBar({ multiplier }: { multiplier: number }) {
  const isPositive = multiplier >= 1;
  const width = Math.min(Math.abs((multiplier - 1) / 2) * 100, 100);
  return (
    <div className="flex items-center gap-2">
      <div className="w-20 flex justify-end">
        {!isPositive && (
          <div className="h-2 rounded-full bg-red-400" style={{ width: `${width}%` }} />
        )}
      </div>
      <span className={`text-sm font-bold w-12 text-center ${isPositive ? "text-emerald-600" : "text-red-600"}`}>
        {multiplier}×
      </span>
      <div className="w-20">
        {isPositive && (
          <div className="h-2 rounded-full bg-emerald-400" style={{ width: `${width}%` }} />
        )}
      </div>
    </div>
  );
}

function InsightCardComponent({ card }: { card: InsightCard }) {
  const isGood = card.direction === "positive";
  const border = card.outcome === "Promotion"
    ? "border-l-4 border-emerald-400"
    : isGood ? "border-l-4 border-blue-400" : "border-l-4 border-red-400";
  return (
    <div className={`bg-white rounded-xl border border-gray-200 ${border} p-4 space-y-1`}>
      <div className="flex items-center gap-2">
        <span className="text-lg">{card.icon}</span>
        <span className="text-xs font-semibold text-gray-500 uppercase">{card.outcome}</span>
      </div>
      <p className="font-semibold text-gray-900 text-sm">{card.headline}</p>
      <p className="text-xs text-gray-500">{card.detail}</p>
      <MultiplierBar multiplier={card.multiplier} />
    </div>
  );
}

export default function OutcomeCorrelation() {
  const [annotatedFiles, setAnnotatedFiles] = useState<{ filename: string; path: string }[]>([]);
  const [outcomeFiles, setOutcomeFiles] = useState<{ filename: string; path: string }[]>([]);
  const [annotatedFile, setAnnotatedFile] = useState("");
  const [outcomeFile, setOutcomeFile] = useState("");
  const [result, setResult] = useState<CorrelationResult | null>(null);
  const [radar, setRadar] = useState<RetentionRadarResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [activeTab, setActiveTab] = useState<"insights" | "models" | "radar">("insights");
  const [selectedRadarRow, setSelectedRadarRow] = useState<RadarRow | null>(null);
  const [copiedPrefill, setCopiedPrefill] = useState<string | null>(null);

  useEffect(() => {
    listOutcomeFiles()
      .then((d) => {
        setAnnotatedFiles(d.annotated);
        setOutcomeFiles(d.outcomes);
        if (d.outcomes.length) setOutcomeFile(d.outcomes[0].path);
      })
      .catch(() => {});
  }, []);

  async function run() {
    if (!annotatedFile || !outcomeFile) return;
    setLoading(true);
    setError("");
    setResult(null);
    setRadar(null);
    try {
      const [corr, rad] = await Promise.all([
        runCorrelation(annotatedFile, outcomeFile),
        getRetentionRadar(annotatedFile, outcomeFile),
      ]);
      setResult(corr);
      setRadar(rad);
      setActiveTab("insights");
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  function handleGhostWriterPrefill(row: RadarRow) {
    const p = row.ghostwriter_prefill;
    const text = `Employee: ${p.employee_name}\nRole: ${p.role}\nContext: ${p.context}\nTone: ${p.tone}`;
    navigator.clipboard.writeText(text).then(() => {
      setCopiedPrefill(row.employee_name);
      setTimeout(() => setCopiedPrefill(null), 2000);
    });
  }

  const tabs = [
    { id: "insights", label: "💡 Insight Cards" },
    { id: "models",   label: "📊 Model Details" },
    { id: "radar",    label: `🎯 90-Day Retention Radar${radar ? ` (${radar.at_risk_count})` : ""}` },
  ] as const;

  // Feature importance chart data
  function fiData(importances: { feature: string; importance: number }[]) {
    return importances.map((f) => ({
      name: cleanFeatureName(f.feature).slice(0, 22),
      value: f.importance,
      abs: Math.abs(f.importance),
    })).sort((a, b) => b.abs - a.abs);
  }

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Outcome Correlation Engine</h1>
        <p className="text-sm text-gray-500 mt-1">
          Connects recognition patterns to real business outcomes — promotion, attrition, and performance.
          Turns descriptive analytics into a <strong>decision-support system</strong>.
        </p>
      </div>

      {/* Controls */}
      <div className="bg-white rounded-xl border border-gray-200 p-4 flex flex-wrap gap-4 items-end">
        <div className="flex-1 min-w-48">
          <label className="block text-xs font-medium text-gray-600 mb-1">Annotated Recognition File</label>
          <select
            className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
            value={annotatedFile}
            onChange={(e) => setAnnotatedFile(e.target.value)}
          >
            <option value="">Select annotated file…</option>
            {annotatedFiles.map((f) => (
              <option key={f.path} value={f.path}>{f.filename}</option>
            ))}
          </select>
        </div>
        <div className="flex-1 min-w-48">
          <label className="block text-xs font-medium text-gray-600 mb-1">Employee Outcomes File</label>
          <select
            className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
            value={outcomeFile}
            onChange={(e) => setOutcomeFile(e.target.value)}
          >
            <option value="">Select outcomes file…</option>
            {outcomeFiles.map((f) => (
              <option key={f.path} value={f.path}>{f.filename}</option>
            ))}
          </select>
        </div>
        <button
          type="button" onClick={run}
          disabled={!annotatedFile || !outcomeFile || loading}
          className="px-5 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
        >
          {loading ? "Correlating…" : "Run Analysis"}
        </button>
      </div>

      <p className="text-xs text-gray-400">
        💡 Use <code>tests/data/annotated_medium.csv</code> + <code>tests/data/outcomes.csv</code> to get started instantly.
      </p>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-sm text-red-700">{error}</div>
      )}

      {result && radar && (
        <>
          {/* Summary strip */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-white rounded-xl border border-gray-200 p-4">
              <p className="text-xs text-gray-500 mb-1">Employees Analysed</p>
              <p className="text-2xl font-bold text-gray-900">{result.total_employees}</p>
            </div>
            <div className="bg-white rounded-xl border border-gray-200 p-4">
              <p className="text-xs text-gray-500 mb-1">Attrition Model AUC</p>
              <p className="text-2xl font-bold text-gray-900">
                {result.models.attrition?.auc_score?.toFixed(3) ?? "—"}
              </p>
              <p className="text-xs text-gray-400">ROC-AUC (0.5 = random, 1.0 = perfect)</p>
            </div>
            <div className="bg-white rounded-xl border border-gray-200 p-4">
              <p className="text-xs text-gray-500 mb-1">Promotion Model AUC</p>
              <p className="text-2xl font-bold text-gray-900">
                {result.models.promotion?.auc_score?.toFixed(3) ?? "—"}
              </p>
            </div>
            <div className="bg-white rounded-xl border border-gray-200 p-4">
              <p className="text-xs text-gray-500 mb-1">At-Risk Employees</p>
              <p className="text-2xl font-bold text-red-500">{radar.at_risk_count}</p>
              <p className="text-xs text-gray-400">with retention radar data</p>
            </div>
          </div>

          {/* Tabs */}
          <div className="flex gap-1 bg-gray-100 rounded-xl p-1 w-fit">
            {tabs.map((t) => (
              <button
                key={t.id} type="button"
                onClick={() => setActiveTab(t.id)}
                className={`px-4 py-1.5 rounded-lg text-sm font-medium transition-colors ${
                  activeTab === t.id ? "bg-white text-indigo-700 shadow-sm" : "text-gray-500 hover:text-gray-700"
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          {/* Tab: Insight Cards */}
          {activeTab === "insights" && (
            <div className="space-y-4">
              <p className="text-sm text-gray-500">
                These cards translate ML model outputs into plain-English business intelligence.
              </p>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {result.insights.map((card, i) => (
                  <InsightCardComponent key={i} card={card} />
                ))}
              </div>
              {result.insights.length === 0 && (
                <p className="text-sm text-gray-400">No strong correlations found — try a larger dataset.</p>
              )}

              {/* Quick scatter proxy: attrition risk distribution */}
              <div className="bg-white rounded-xl border border-gray-200 p-5">
                <h2 className="text-sm font-semibold text-gray-700 mb-4">Top At-Risk Employees — Attrition Risk Score</h2>
                <ResponsiveContainer width="100%" height={220}>
                  <BarChart
                    data={result.top_at_risk_employees.slice(0, 15).map((e) => ({
                      name: e.employee_name.split(" ")[0],
                      fullName: e.employee_name,
                      risk: e.attrition_risk_pct,
                      gap: e.recognition_gap_days,
                    }))}
                    margin={{ bottom: 20 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="name" tick={{ fontSize: 10 }} angle={-30} textAnchor="end" height={45} />
                    <YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} tick={{ fontSize: 11 }} />
                    <Tooltip
                      labelFormatter={(_, p) => p?.[0]?.payload?.fullName ?? ""}
                      formatter={(v: any) => [`${Number(v).toFixed(1)}%`, "Attrition Risk"]}
                    />
                    <Bar dataKey="risk" radius={[4, 4, 0, 0]}>
                      {result.top_at_risk_employees.slice(0, 15).map((e, i) => (
                        <Cell key={i} fill={riskColour(e.attrition_risk_pct)} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          {/* Tab: Model Details */}
          {activeTab === "models" && (
            <div className="space-y-4">
              {(["promotion", "attrition", "performance"] as const).map((key) => {
                const m = result.models[key];
                if (!m) return null;
                const colour = key === "promotion" ? "#10b981" : key === "attrition" ? "#ef4444" : "#6366f1";
                const metric = key === "performance"
                  ? `R² = ${m.r2_score?.toFixed(3)}`
                  : `AUC = ${m.auc_score?.toFixed(3)}`;
                const rate = key === "performance"
                  ? `Avg rating: ${m.mean_rating}`
                  : `Base rate: ${m.baseline_rate}%`;
                return (
                  <div key={key} className="bg-white rounded-xl border border-gray-200 p-5">
                    <div className="flex justify-between items-start mb-4">
                      <div>
                        <h2 className="font-semibold text-gray-900 capitalize">{key} Model</h2>
                        <p className="text-xs text-gray-400">{m.model} · {m.n_total} employees · {rate}</p>
                      </div>
                      <span className="text-sm font-bold px-3 py-1 rounded-full text-white" style={{ background: colour }}>
                        {metric}
                      </span>
                    </div>
                    <ResponsiveContainer width="100%" height={200}>
                      <BarChart data={fiData(m.feature_importances)} layout="vertical" margin={{ left: 10, right: 40 }}>
                        <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                        <XAxis type="number" tick={{ fontSize: 10 }} />
                        <YAxis type="category" dataKey="name" width={160} tick={{ fontSize: 10 }} />
                        <Tooltip formatter={(v: any) => [Number(v).toFixed(4), "Coefficient"]} />
                        <Bar dataKey="value" radius={[0, 4, 4, 0]}>
                          {fiData(m.feature_importances).map((d, i) => (
                            <Cell key={i} fill={d.value >= 0 ? colour : "#9ca3af"} />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                );
              })}
            </div>
          )}

          {/* Tab: 90-Day Retention Radar */}
          {activeTab === "radar" && (
            <div className="space-y-4">
              <div className="bg-amber-50 border border-amber-200 rounded-lg p-3 text-sm text-amber-800">
                <strong>🎯 Retention Radar</strong> — employees most likely to leave in the next 90 days,
                with a specific recommended action and one-click Ghost-Writer prefill.
                {radar.model_auc && ` Model AUC: ${radar.model_auc.toFixed(3)}.`}
              </div>

              <div className="space-y-3">
                {radar.radar.map((row) => (
                  <div
                    key={row.employee_name}
                    className={`bg-white rounded-xl border p-4 cursor-pointer transition-shadow hover:shadow-md ${
                      selectedRadarRow?.employee_name === row.employee_name ? "border-indigo-400" : "border-gray-200"
                    }`}
                    onClick={() => setSelectedRadarRow(
                      selectedRadarRow?.employee_name === row.employee_name ? null : row
                    )}
                  >
                    <div className="flex items-start justify-between">
                      <div className="flex items-center gap-3">
                        {/* Risk ring */}
                        <div className="relative w-12 h-12 flex-shrink-0">
                          <svg width="48" height="48">
                            <circle cx="24" cy="24" r="20" fill="none" stroke="#e5e7eb" strokeWidth={5} />
                            <circle
                              cx="24" cy="24" r="20" fill="none"
                              stroke={riskColour(row.attrition_risk_pct)} strokeWidth={5}
                              strokeDasharray={`${(row.attrition_risk_pct / 100) * 125.6} 125.6`}
                              strokeLinecap="round"
                              transform="rotate(-90 24 24)"
                            />
                            <text x="50%" y="50%" textAnchor="middle" dominantBaseline="central"
                              fontSize={11} fontWeight="bold" fill={riskColour(row.attrition_risk_pct)}>
                              {row.attrition_risk_pct.toFixed(0)}%
                            </text>
                          </svg>
                        </div>
                        <div>
                          <p className="font-semibold text-gray-900">{row.employee_name}</p>
                          <p className="text-xs text-gray-400">{row.job_title} · {row.department}</p>
                          <span className={`text-xs font-semibold px-2 py-0.5 rounded-full border ${riskBg(row.risk_level)}`}>
                            {row.risk_level} Risk
                          </span>
                        </div>
                      </div>
                      <div className="text-right text-xs text-gray-500 space-y-0.5">
                        <p>{row.total_awards} awards · {row.recognition_gap_days}d gap</p>
                        <p>{row.category_diversity} categories</p>
                      </div>
                    </div>

                    {/* Recommended action */}
                    <div className="mt-3 bg-indigo-50 border border-indigo-100 rounded-lg px-3 py-2 flex items-center justify-between">
                      <p className="text-xs text-indigo-800">
                        <strong>Recommended:</strong> {row.recommended_action}
                      </p>
                      <button
                        type="button"
                        onClick={(e) => { e.stopPropagation(); handleGhostWriterPrefill(row); }}
                        className="text-xs bg-indigo-600 text-white px-2.5 py-1 rounded-md hover:bg-indigo-700 flex-shrink-0 ml-3"
                      >
                        {copiedPrefill === row.employee_name ? "✓ Copied!" : "Copy for Ghost-Writer →"}
                      </button>
                    </div>

                    {/* Expanded: missing categories */}
                    {selectedRadarRow?.employee_name === row.employee_name && (
                      <div className="mt-3 pt-3 border-t border-gray-100 space-y-2">
                        <p className="text-xs font-semibold text-gray-500">Missing recognition categories:</p>
                        <div className="flex flex-wrap gap-1.5">
                          {row.missing_categories.map((c) => (
                            <span key={c} className="bg-red-50 text-red-600 border border-red-100 text-xs px-2 py-0.5 rounded-full">{c}</span>
                          ))}
                          {row.missing_categories.length === 0 && (
                            <span className="text-xs text-gray-400">No missing categories</span>
                          )}
                        </div>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
