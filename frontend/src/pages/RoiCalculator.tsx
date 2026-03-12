import { useEffect, useState } from "react";
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, Cell, ReferenceLine,
} from "recharts";
import { listRoiFiles, calculateRoi } from "../api/roi";
import type { RoiResult, DeptBreakdown } from "../api/roi";

const fmt = (n: number) =>
  n >= 1_000_000
    ? `$${(n / 1_000_000).toFixed(2)}M`
    : `$${n.toLocaleString()}`;

function StatCard({
  label, value, sub, colour = "indigo",
}: { label: string; value: string; sub?: string; colour?: string }) {
  const border: Record<string, string> = {
    indigo: "border-indigo-500", green: "border-green-500",
    red: "border-red-500", amber: "border-amber-500",
  };
  const text: Record<string, string> = {
    indigo: "text-indigo-700", green: "text-green-700",
    red: "text-red-700", amber: "text-amber-700",
  };
  return (
    <div className={`bg-white rounded-xl border-l-4 ${border[colour]} p-4 shadow-sm`}>
      <p className="text-xs text-gray-500 font-medium uppercase tracking-wide">{label}</p>
      <p className={`text-2xl font-bold mt-1 ${text[colour]}`}>{value}</p>
      {sub && <p className="text-xs text-gray-400 mt-1">{sub}</p>}
    </div>
  );
}

function NumberInput({
  label, value, onChange, prefix = "$", step = 1000,
}: { label: string; value: number; onChange: (v: number) => void; prefix?: string; step?: number }) {
  return (
    <div>
      <label className="block text-xs font-medium text-gray-600 mb-1">{label}</label>
      <div className="flex items-center border border-gray-300 rounded-lg overflow-hidden">
        <span className="px-3 py-2 bg-gray-50 text-gray-500 text-sm border-r border-gray-300">{prefix}</span>
        <input
          type="number"
          value={value}
          step={step}
          onChange={(e) => onChange(Number(e.target.value))}
          className="flex-1 px-3 py-2 text-sm focus:outline-none"
        />
      </div>
    </div>
  );
}

export default function RoiCalculator() {
  const [annotatedFiles, setAnnotatedFiles] = useState<{ filename: string; path: string }[]>([]);
  const [outcomeFiles,   setOutcomeFiles]   = useState<{ filename: string; path: string }[]>([]);
  const [annotatedFile,  setAnnotatedFile]  = useState("");
  const [outcomeFile,    setOutcomeFile]    = useState("");
  const [replacementCost, setReplacementCost] = useState(15000);
  const [avgSalary,        setAvgSalary]       = useState(85000);
  const [programmeCost,    setProgrammeCost]   = useState(50000);
  const [result, setResult] = useState<RoiResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error,   setError]   = useState("");
  const [activeTab, setActiveTab] = useState<"overview" | "departments" | "employees" | "whatif">("overview");

  useEffect(() => {
    listRoiFiles()
      .then((d) => {
        setAnnotatedFiles(d.annotated);
        setOutcomeFiles(d.outcomes);
        if (d.annotated.length) setAnnotatedFile(d.annotated[0].path);
        if (d.outcomes.length)  setOutcomeFile(d.outcomes[0].path);
      })
      .catch(() => {});
  }, []);

  async function run() {
    if (!annotatedFile || !outcomeFile) return;
    setLoading(true);
    setError("");
    try {
      const data = await calculateRoi(annotatedFile, outcomeFile, replacementCost, avgSalary, programmeCost);
      setResult(data);
      setActiveTab("overview");
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  const deptChartData = result?.department_breakdown.slice(0, 10).map((d) => ({
    name:     d.department.length > 20 ? d.department.slice(0, 20) + "…" : d.department,
    fullName: d.department,
    cost:     d.projected_cost,
    savings:  d.potential_savings,
    atRisk:   d.at_risk_count,
  })) ?? [];

  const whatIfData = result?.what_if_scenarios.map((s) => ({
    name:    `${s.gap_closure_rate_pct}%`,
    savings: s.estimated_savings,
    netRoi:  s.net_roi,
  })) ?? [];

  const tabs = [
    { id: "overview",    label: "Overview" },
    { id: "departments", label: "By Department" },
    { id: "employees",   label: "At-Risk Employees" },
    { id: "whatif",      label: "What-If Scenarios" },
  ] as const;

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Recognition ROI Calculator</h1>
        <p className="text-sm text-gray-500 mt-1">
          Quantify the financial cost of recognition gaps and project savings from closing them.
        </p>
      </div>

      {/* Inputs */}
      <div className="bg-white rounded-xl border border-gray-200 p-5 space-y-4">
        <h2 className="text-sm font-semibold text-gray-700">Configuration</h2>
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">Annotated File</label>
            <select
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
              value={annotatedFile}
              onChange={(e) => setAnnotatedFile(e.target.value)}
            >
              <option value="">Select…</option>
              {annotatedFiles.map((f) => (
                <option key={f.path} value={f.path}>{f.filename}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">Outcomes File</label>
            <select
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
              value={outcomeFile}
              onChange={(e) => setOutcomeFile(e.target.value)}
            >
              <option value="">Select…</option>
              {outcomeFiles.map((f) => (
                <option key={f.path} value={f.path}>{f.filename}</option>
              ))}
            </select>
          </div>
          <NumberInput label="Replacement Cost / Employee" value={replacementCost} onChange={setReplacementCost} />
          <NumberInput label="Avg Annual Salary" value={avgSalary} onChange={setAvgSalary} />
        </div>
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
          <NumberInput label="Annual Programme Budget" value={programmeCost} onChange={setProgrammeCost} />
          <div className="flex items-end">
            <button
              onClick={run}
              disabled={!annotatedFile || !outcomeFile || loading}
              className="w-full px-5 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
            >
              {loading ? "Calculating…" : "Calculate ROI"}
            </button>
          </div>
        </div>
        {error && <p className="text-sm text-red-600">{error}</p>}
      </div>

      {result && (
        <>
          {/* Headline cards */}
          <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
            <StatCard
              label="Projected Attrition Cost"
              value={fmt(result.financial.projected_attrition_cost)}
              sub={`${result.workforce.at_risk_count} employees at risk`}
              colour="red"
            />
            <StatCard
              label="Estimated Savings"
              value={fmt(result.financial.estimated_savings)}
              sub={`${result.financial.attrition_reduction_rate_pct}% attrition reduction`}
              colour="green"
            />
            <StatCard
              label="Net ROI"
              value={`${result.financial.roi_pct > 0 ? "+" : ""}${result.financial.roi_pct}%`}
              sub={`${fmt(result.financial.net_roi)} after programme cost`}
              colour={result.financial.net_roi >= 0 ? "green" : "amber"}
            />
            <StatCard
              label="Payback Period"
              value={`${result.financial.payback_months} mo`}
              sub={`Programme cost: ${fmt(result.inputs.programme_cost)}`}
              colour="indigo"
            />
          </div>

          {/* Tabs */}
          <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
            <div className="flex border-b border-gray-200">
              {tabs.map((t) => (
                <button
                  key={t.id}
                  onClick={() => setActiveTab(t.id)}
                  className={`px-5 py-3 text-sm font-medium border-b-2 transition-colors ${
                    activeTab === t.id
                      ? "border-indigo-600 text-indigo-700"
                      : "border-transparent text-gray-500 hover:text-gray-700"
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>

            <div className="p-5">
              {/* Overview */}
              {activeTab === "overview" && (
                <div className="space-y-6">
                  <div className="grid grid-cols-2 gap-4 md:grid-cols-3">
                    <StatCard label="Total Employees" value={result.workforce.total_employees.toString()} colour="indigo" />
                    <StatCard label="At-Risk Employees" value={result.workforce.at_risk_count.toString()} sub={`${result.workforce.at_risk_pct}% of workforce`} colour="amber" />
                    <StatCard label="Critical Risk" value={result.workforce.critical_risk_count.toString()} sub="Gap + low frequency" colour="red" />
                    <StatCard label="Recognition Coverage" value={`${result.workforce.recognition_coverage_pct}%`} sub="Employees recognised at least once" colour="green" />
                    <StatCard label="Total Awards Given" value={result.workforce.total_awards_given.toLocaleString()} colour="indigo" />
                    <StatCard label="Cost Per Recognised Employee" value={fmt(result.financial.cost_per_recognised_employee)} sub="Programme cost ÷ recipients" colour="indigo" />
                  </div>

                  {/* Benchmark notes */}
                  <div className="bg-blue-50 rounded-lg p-4 space-y-2">
                    <p className="text-xs font-semibold text-blue-800 uppercase tracking-wide">Benchmark Sources</p>
                    {Object.values(result.benchmarks).map((note, i) => (
                      <p key={i} className="text-xs text-blue-700">{note}</p>
                    ))}
                  </div>
                </div>
              )}

              {/* By Department */}
              {activeTab === "departments" && (
                <div className="space-y-5">
                  <div className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={deptChartData} margin={{ left: 20, right: 10 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                        <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                        <YAxis tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} tick={{ fontSize: 10 }} />
                        <Tooltip
                          formatter={(v: any, name: any) => [fmt(v), name === "cost" ? "Projected Cost" : "Potential Savings"]}
                          labelFormatter={(l: any) => deptChartData.find((d) => d.name === l)?.fullName ?? l}
                        />
                        <Bar dataKey="cost" name="cost" fill="#ef4444" radius={[4, 4, 0, 0]} />
                        <Bar dataKey="savings" name="savings" fill="#10b981" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="min-w-full text-sm">
                      <thead>
                        <tr className="bg-gray-50 text-left text-xs text-gray-500 uppercase">
                          <th className="px-3 py-2">Department</th>
                          <th className="px-3 py-2 text-right">Employees</th>
                          <th className="px-3 py-2 text-right">At Risk</th>
                          <th className="px-3 py-2 text-right">At Risk %</th>
                          <th className="px-3 py-2 text-right">Projected Cost</th>
                          <th className="px-3 py-2 text-right">Potential Savings</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-gray-100">
                        {result.department_breakdown.map((d) => (
                          <tr key={d.department} className="hover:bg-gray-50">
                            <td className="px-3 py-2 font-medium">{d.department}</td>
                            <td className="px-3 py-2 text-right">{d.total_employees}</td>
                            <td className="px-3 py-2 text-right">
                              <span className={`font-semibold ${d.at_risk_pct > 50 ? "text-red-600" : d.at_risk_pct > 30 ? "text-amber-600" : "text-gray-700"}`}>
                                {d.at_risk_count}
                              </span>
                            </td>
                            <td className="px-3 py-2 text-right">{d.at_risk_pct}%</td>
                            <td className="px-3 py-2 text-right text-red-600 font-medium">{fmt(d.projected_cost)}</td>
                            <td className="px-3 py-2 text-right text-green-600 font-medium">{fmt(d.potential_savings)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* At-Risk Employees */}
              {activeTab === "employees" && (
                <div className="space-y-4">
                  <p className="text-sm text-gray-500">Top 10 employees by recognition gap — prioritise these for immediate outreach.</p>
                  <div className="overflow-x-auto">
                    <table className="min-w-full text-sm">
                      <thead>
                        <tr className="bg-gray-50 text-left text-xs text-gray-500 uppercase">
                          <th className="px-3 py-2">Name</th>
                          <th className="px-3 py-2">Department</th>
                          <th className="px-3 py-2">Title</th>
                          <th className="px-3 py-2 text-right">Gap (Days)</th>
                          <th className="px-3 py-2 text-right">Awards / Quarter</th>
                          <th className="px-3 py-2 text-right">Replacement Cost</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-gray-100">
                        {result.top_at_risk.map((e, i) => (
                          <tr key={i} className="hover:bg-gray-50">
                            <td className="px-3 py-2 font-medium">{e.name}</td>
                            <td className="px-3 py-2 text-gray-500">{e.department}</td>
                            <td className="px-3 py-2 text-gray-500">{e.job_title}</td>
                            <td className="px-3 py-2 text-right">
                              <span className={`font-semibold ${e.recognition_gap_days > 180 ? "text-red-600" : e.recognition_gap_days > 90 ? "text-amber-600" : "text-gray-700"}`}>
                                {e.recognition_gap_days}
                              </span>
                            </td>
                            <td className="px-3 py-2 text-right">{e.awards_per_quarter.toFixed(2)}</td>
                            <td className="px-3 py-2 text-right text-red-600 font-medium">{fmt(e.replacement_cost)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* What-If */}
              {activeTab === "whatif" && (
                <div className="space-y-5">
                  <p className="text-sm text-gray-500">
                    Estimated savings at different recognition gap closure rates. The baseline (31%) is based on Gallup/SHRM research.
                  </p>
                  <div className="h-64">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={whatIfData} margin={{ left: 20, right: 10 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                        <XAxis dataKey="name" label={{ value: "Gap Closure Rate", position: "insideBottom", offset: -2, fontSize: 11 }} />
                        <YAxis tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} tick={{ fontSize: 10 }} />
                        <Tooltip formatter={(v: any, name: any) => [fmt(v), name === "savings" ? "Estimated Savings" : "Net ROI"]} />
                        <ReferenceLine y={0} stroke="#6b7280" />
                        <Bar dataKey="savings" name="savings" radius={[4, 4, 0, 0]}>
                          {whatIfData.map((entry, i) => (
                            <Cell key={i} fill={entry.netRoi >= 0 ? "#10b981" : "#f59e0b"} />
                          ))}
                        </Bar>
                        <Bar dataKey="netRoi" name="netRoi" radius={[4, 4, 0, 0]}>
                          {whatIfData.map((entry, i) => (
                            <Cell key={i} fill={entry.netRoi >= 0 ? "#6366f1" : "#ef4444"} />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                  <div className="overflow-x-auto">
                    <table className="min-w-full text-sm">
                      <thead>
                        <tr className="bg-gray-50 text-left text-xs text-gray-500 uppercase">
                          <th className="px-3 py-2">Gap Closure Rate</th>
                          <th className="px-3 py-2 text-right">Estimated Savings</th>
                          <th className="px-3 py-2 text-right">Net ROI (after programme cost)</th>
                          <th className="px-3 py-2 text-right">ROI %</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-gray-100">
                        {result.what_if_scenarios.map((s) => (
                          <tr
                            key={s.gap_closure_rate_pct}
                            className={`hover:bg-gray-50 ${s.gap_closure_rate_pct === result.financial.attrition_reduction_rate_pct ? "bg-indigo-50 font-semibold" : ""}`}
                          >
                            <td className="px-3 py-2">
                              {s.gap_closure_rate_pct}%
                              {s.gap_closure_rate_pct === result.financial.attrition_reduction_rate_pct && (
                                <span className="ml-2 text-xs bg-indigo-100 text-indigo-700 px-1.5 py-0.5 rounded">baseline</span>
                              )}
                            </td>
                            <td className="px-3 py-2 text-right text-green-700">{fmt(s.estimated_savings)}</td>
                            <td className={`px-3 py-2 text-right font-medium ${s.net_roi >= 0 ? "text-green-700" : "text-red-600"}`}>
                              {s.net_roi >= 0 ? "+" : ""}{fmt(s.net_roi)}
                            </td>
                            <td className={`px-3 py-2 text-right ${s.roi_pct >= 0 ? "text-green-700" : "text-red-600"}`}>
                              {s.roi_pct >= 0 ? "+" : ""}{s.roi_pct}%
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
