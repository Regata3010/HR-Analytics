import { useEffect, useState } from "react";
import { listPulseFiles, getSlackPreview } from "../api/pulse";
import type { PulseSummary, PulseAlert, DroughtEmployee, InactiveManager, SlackPreview } from "../api/pulse";

const SEV_COLOURS: Record<string, string> = {
  Critical: "bg-red-100 text-red-700 border-red-200",
  Warning:  "bg-amber-100 text-amber-700 border-amber-200",
  Info:     "bg-blue-100 text-blue-700 border-blue-200",
};
const SEV_DOT: Record<string, string> = {
  Critical: "bg-red-500",
  Warning:  "bg-amber-400",
  Info:     "bg-blue-400",
};

function SeverityBadge({ sev }: { sev: string }) {
  return (
    <span className={`inline-flex items-center gap-1 text-xs font-medium px-2 py-0.5 rounded-full border ${SEV_COLOURS[sev] ?? "bg-gray-100 text-gray-600"}`}>
      <span className={`w-1.5 h-1.5 rounded-full ${SEV_DOT[sev] ?? "bg-gray-400"}`} />
      {sev}
    </span>
  );
}

function AlertCard({ alert }: { alert: PulseAlert }) {
  return (
    <div className={`rounded-lg border p-4 ${SEV_COLOURS[alert.severity] ?? "bg-gray-50 border-gray-200"}`}>
      <div className="flex items-start justify-between gap-2">
        <p className="text-sm font-semibold">{alert.title}</p>
        <SeverityBadge sev={alert.severity} />
      </div>
      <p className="text-sm mt-1 opacity-90">{alert.message}</p>
      <p className="text-xs mt-2 opacity-70 italic">{alert.action}</p>
    </div>
  );
}

function SlackMessagePreview({ digest }: { digest: PulseSummary }) {
  const vol = digest.volume;
  const trend = vol.trend === "up" ? "↑" : vol.trend === "down" ? "↓" : "→";
  const deltaStr = `${vol.delta_pct >= 0 ? "+" : ""}${vol.delta_pct}%`;
  const droughtSev = digest.drought_count > 10 ? "red" : digest.drought_count > 5 ? "amber" : "green";
  const droughtColour = droughtSev === "red" ? "text-red-600" : droughtSev === "amber" ? "text-amber-600" : "text-green-600";

  return (
    <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden font-sans">
      {/* Slack-style header bar */}
      <div className="bg-[#4A154B] px-5 py-3 flex items-center gap-3">
        <div className="flex gap-1.5">
          <span className="w-3 h-3 rounded-full bg-red-400" />
          <span className="w-3 h-3 rounded-full bg-yellow-400" />
          <span className="w-3 h-3 rounded-full bg-green-400" />
        </div>
        <p className="text-white text-xs font-medium"># hr-recognition-pulse</p>
      </div>

      {/* Bot message */}
      <div className="p-5 space-y-4">
        <div className="flex items-start gap-3">
          <div className="w-9 h-9 rounded-lg bg-indigo-600 flex items-center justify-center text-white text-sm font-bold shrink-0">P</div>
          <div className="flex-1">
            <div className="flex items-baseline gap-2">
              <span className="font-semibold text-sm text-gray-900">RecognitionPulse</span>
              <span className="text-xs text-gray-400">App</span>
              <span className="text-xs text-gray-400">{digest.as_of}</span>
            </div>

            {/* Header block */}
            <div className="mt-2 bg-gray-50 rounded-lg border border-gray-200 p-4 space-y-3">
              <p className="font-bold text-gray-900">Recognition Pulse — Week of {digest.as_of}</p>
              <div className="h-px bg-gray-200" />

              {/* 4-field grid */}
              <div className="grid grid-cols-2 gap-3 text-sm">
                <div>
                  <p className="text-gray-500 text-xs">Awards This Week</p>
                  <p className="font-semibold text-gray-900">{vol.this_week} <span className={vol.trend === "up" ? "text-green-600" : vol.trend === "down" ? "text-red-600" : "text-gray-500"}>{trend} {deltaStr}</span></p>
                </div>
                <div>
                  <p className="text-gray-500 text-xs">Top Category</p>
                  <p className="font-semibold text-gray-900">{digest.top_category} ({digest.top_category_count})</p>
                </div>
                <div>
                  <p className="text-gray-500 text-xs">Recipients</p>
                  <p className="font-semibold text-gray-900">{digest.recipients_this_week} employees</p>
                </div>
                <div>
                  <p className="text-gray-500 text-xs">Recognition Droughts</p>
                  <p className={`font-semibold ${droughtColour}`}>{digest.drought_count} employees (60+ days)</p>
                </div>
              </div>

              {/* Critical alerts inline */}
              {digest.alerts.filter(a => a.severity === "Critical").slice(0, 2).map((a, i) => (
                <div key={i} className="bg-red-50 border border-red-200 rounded p-2">
                  <p className="text-xs font-semibold text-red-700">{a.title}</p>
                  <p className="text-xs text-red-600 mt-0.5">{a.message}</p>
                </div>
              ))}

              {/* Top droughts */}
              {digest.droughts.slice(0, 4).length > 0 && (
                <div>
                  <p className="text-xs font-semibold text-gray-600 mb-1">Employees Needing Recognition</p>
                  {digest.droughts.slice(0, 4).map((d, i) => (
                    <p key={i} className="text-xs text-gray-700">• {d.employee_name} ({d.department}) — {d.days_since_last_recognition} days</p>
                  ))}
                </div>
              )}

              <div className="h-px bg-gray-200" />

              {/* CTA buttons */}
              <div className="flex gap-2">
                <button className="px-3 py-1.5 bg-indigo-600 text-white text-xs font-medium rounded hover:bg-indigo-700">
                  Open HR Dashboard
                </button>
                <button className="px-3 py-1.5 border border-gray-300 text-gray-700 text-xs font-medium rounded hover:bg-gray-50">
                  View At-Risk Employees
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function PulseBot() {
  const [files, setFiles]   = useState<{ filename: string; path: string }[]>([]);
  const [file, setFile]     = useState("");
  const [data, setData]     = useState<SlackPreview | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError]   = useState("");
  const [activeTab, setActiveTab] = useState<"digest" | "alerts" | "droughts" | "managers" | "payload">("digest");
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    listPulseFiles()
      .then((f) => { setFiles(f); if (f.length) setFile(f[0].path); })
      .catch(() => {});
  }, []);

  async function run() {
    if (!file) return;
    setLoading(true);
    setError("");
    try {
      const d = await getSlackPreview(file);
      setData(d);
      setActiveTab("digest");
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  function copyPayload() {
    if (!data) return;
    navigator.clipboard.writeText(JSON.stringify(data.slack_blocks, null, 2));
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  const tabs = [
    { id: "digest",   label: "Slack Preview" },
    { id: "alerts",   label: `Alerts (${data?.digest.alerts.length ?? 0})` },
    { id: "droughts", label: `Droughts (${data?.digest.drought_count ?? 0})` },
    { id: "managers", label: `Inactive Managers (${data?.digest.inactive_manager_count ?? 0})` },
    { id: "payload",  label: "JSON Payload" },
  ] as const;

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Recognition Pulse Bot</h1>
        <p className="text-sm text-gray-500 mt-1">
          Weekly recognition health digest — formatted for Slack delivery.
        </p>
      </div>

      {/* Controls */}
      <div className="bg-white rounded-xl border border-gray-200 p-4 flex flex-wrap gap-4 items-end">
        <div className="flex-1 min-w-48">
          <label className="block text-xs font-medium text-gray-600 mb-1">Annotated File</label>
          <select
            className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
            value={file}
            onChange={(e) => setFile(e.target.value)}
          >
            <option value="">Select a file…</option>
            {files.map((f) => (
              <option key={f.path} value={f.path}>{f.filename}</option>
            ))}
          </select>
        </div>
        <button
          onClick={run}
          disabled={!file || loading}
          className="px-5 py-2 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50"
        >
          {loading ? "Generating…" : "Generate Digest"}
        </button>
        {error && <p className="text-sm text-red-600 w-full">{error}</p>}
      </div>

      {data && (
        <>
          {/* Stats row */}
          <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
            {[
              { label: "Awards This Week", value: data.digest.volume.this_week.toString(), colour: "indigo" },
              { label: "vs Prior Week", value: `${data.digest.volume.delta_pct >= 0 ? "+" : ""}${data.digest.volume.delta_pct}%`, colour: data.digest.volume.trend === "up" ? "green" : data.digest.volume.trend === "down" ? "red" : "indigo" },
              { label: "Recipients", value: data.digest.recipients_this_week.toString(), colour: "indigo" },
              { label: "Droughts", value: data.digest.drought_count.toString(), colour: data.digest.drought_count > 10 ? "red" : "amber" },
              { label: "Inactive Managers", value: data.digest.inactive_manager_count.toString(), colour: data.digest.inactive_manager_count > 5 ? "red" : "amber" },
            ].map((s) => {
              const border: Record<string, string> = { indigo: "border-indigo-500", green: "border-green-500", red: "border-red-500", amber: "border-amber-500" };
              const text: Record<string, string>   = { indigo: "text-indigo-700", green: "text-green-700", red: "text-red-700", amber: "text-amber-700" };
              return (
                <div key={s.label} className={`bg-white rounded-xl border-l-4 ${border[s.colour]} p-3 shadow-sm`}>
                  <p className="text-xs text-gray-500">{s.label}</p>
                  <p className={`text-xl font-bold mt-0.5 ${text[s.colour]}`}>{s.value}</p>
                </div>
              );
            })}
          </div>

          {/* Tabs */}
          <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
            <div className="flex border-b border-gray-200 overflow-x-auto">
              {tabs.map((t) => (
                <button
                  key={t.id}
                  onClick={() => setActiveTab(t.id)}
                  className={`px-4 py-3 text-sm font-medium whitespace-nowrap border-b-2 transition-colors ${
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
              {/* Slack digest preview */}
              {activeTab === "digest" && (
                <div className="space-y-4">
                  <div className="flex justify-between items-center">
                    <p className="text-sm text-gray-500">This is what the Slack message looks like in a channel.</p>
                    <button
                      onClick={copyPayload}
                      className="px-4 py-1.5 border border-gray-300 text-gray-700 text-xs font-medium rounded-lg hover:bg-gray-50"
                    >
                      {copied ? "Copied!" : "Copy Slack Payload"}
                    </button>
                  </div>
                  <SlackMessagePreview digest={data.digest} />
                  <p className="text-xs text-gray-400 italic">{data.webhook_tip}</p>
                </div>
              )}

              {/* Alert feed */}
              {activeTab === "alerts" && (
                <div className="space-y-3">
                  {data.digest.alerts.length === 0 && (
                    <p className="text-sm text-gray-500">No alerts this week.</p>
                  )}
                  {data.digest.alerts.map((a, i) => (
                    <AlertCard key={i} alert={a} />
                  ))}
                </div>
              )}

              {/* Droughts */}
              {activeTab === "droughts" && (
                <div className="space-y-3">
                  <p className="text-sm text-gray-500">Employees who have not been recognised in 60+ days.</p>
                  <div className="overflow-x-auto">
                    <table className="min-w-full text-sm">
                      <thead>
                        <tr className="bg-gray-50 text-left text-xs text-gray-500 uppercase">
                          <th className="px-3 py-2">Employee</th>
                          <th className="px-3 py-2">Department</th>
                          <th className="px-3 py-2">Title</th>
                          <th className="px-3 py-2 text-right">Days Since Recognition</th>
                          <th className="px-3 py-2">Severity</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-gray-100">
                        {data.digest.droughts.map((d, i) => (
                          <tr key={i} className="hover:bg-gray-50">
                            <td className="px-3 py-2 font-medium">{d.employee_name}</td>
                            <td className="px-3 py-2 text-gray-500">{d.department}</td>
                            <td className="px-3 py-2 text-gray-500">{d.job_title}</td>
                            <td className="px-3 py-2 text-right font-semibold">
                              <span className={d.days_since_last_recognition >= 180 ? "text-red-600" : d.days_since_last_recognition >= 90 ? "text-amber-600" : "text-gray-700"}>
                                {d.days_since_last_recognition}
                              </span>
                            </td>
                            <td className="px-3 py-2"><SeverityBadge sev={d.severity} /></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* Inactive managers */}
              {activeTab === "managers" && (
                <div className="space-y-3">
                  <p className="text-sm text-gray-500">Managers who have not given a recognition in 60+ days.</p>
                  <div className="overflow-x-auto">
                    <table className="min-w-full text-sm">
                      <thead>
                        <tr className="bg-gray-50 text-left text-xs text-gray-500 uppercase">
                          <th className="px-3 py-2">Manager</th>
                          <th className="px-3 py-2">Department</th>
                          <th className="px-3 py-2 text-right">Days Since Last Given</th>
                          <th className="px-3 py-2 text-right">Total Given (All Time)</th>
                          <th className="px-3 py-2">Severity</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-gray-100">
                        {data.digest.inactive_managers.map((m, i) => (
                          <tr key={i} className="hover:bg-gray-50">
                            <td className="px-3 py-2 font-medium">{m.manager_name}</td>
                            <td className="px-3 py-2 text-gray-500">{m.department}</td>
                            <td className="px-3 py-2 text-right font-semibold">
                              <span className={m.days_since_last_given >= 120 ? "text-red-600" : "text-amber-600"}>
                                {m.days_since_last_given}
                              </span>
                            </td>
                            <td className="px-3 py-2 text-right">{m.total_awards_ever}</td>
                            <td className="px-3 py-2"><SeverityBadge sev={m.severity} /></td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {/* JSON payload */}
              {activeTab === "payload" && (
                <div className="space-y-3">
                  <div className="flex justify-between items-center">
                    <p className="text-sm text-gray-500">Slack Block Kit JSON — POST to any Incoming Webhook URL.</p>
                    <button
                      onClick={copyPayload}
                      className="px-4 py-1.5 border border-gray-300 text-gray-700 text-xs font-medium rounded-lg hover:bg-gray-50"
                    >
                      {copied ? "Copied!" : "Copy JSON"}
                    </button>
                  </div>
                  <pre className="bg-gray-900 text-green-400 text-xs rounded-lg p-4 overflow-x-auto max-h-96">
                    {JSON.stringify(data.slack_blocks, null, 2)}
                  </pre>
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
