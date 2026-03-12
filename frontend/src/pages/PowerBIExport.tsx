import { useEffect, useState } from "react";
import { listExportFiles, downloadPowerBI } from "../api/export";

type FileEntry = { filename: string; path: string; size_kb: number };

const TIPS = [
  { icon: "🗂", title: "Load All 3 CSVs", body: "Import awards_annotated.csv, hr_employees.csv, and outcomes.csv via Home → Get Data → Text/CSV." },
  { icon: "🔗", title: "Set Relationships", body: "Link awards_annotated[rec_id] ↔ hr_employees[emp_id] (Many-to-One) in the Model view." },
  { icon: "📅", title: "Set Date Types", body: "In Power Query, cast award_date and hire_date columns to Date type for time intelligence." },
  { icon: "📊", title: "Create Measures", body: "Add DAX measures: Total Awards = COUNTROWS(awards_annotated), Avg Specificity = AVERAGE(awards_annotated[specificity_score])." },
  { icon: "🔁", title: "Schedule Refresh", body: "Publish to Power BI Service, then set up a Gateway + scheduled refresh (daily recommended)." },
];

const VISUALS = [
  { name: "Awards by Category",     type: "Column chart",  fields: "category_name, COUNT(award_id)" },
  { name: "Recognition Over Time",  type: "Line chart",    fields: "award_date (month), Total Awards" },
  { name: "Dept × Category Matrix", type: "Matrix",        fields: "department_name, category_name, count" },
  { name: "Subcategory Treemap",    type: "Treemap",       fields: "subcategory_name, count" },
  { name: "Gender Distribution",    type: "Donut chart",   fields: "hr_employees[gender], count (joined)" },
  { name: "Engagement KPIs",        type: "Card visuals",  fields: "Total Awards, Unique Recipients, Avg Gap Days" },
];

export default function PowerBIExport() {
  const [files, setFiles] = useState<{ annotated: FileEntry[]; outcomes: FileEntry[]; hr: FileEntry[] } | null>(null);
  const [selAnnotated, setSelAnnotated] = useState("");
  const [selOutcomes,  setSelOutcomes]  = useState("");
  const [selHr,        setSelHr]        = useState("");
  const [loading,      setLoading]      = useState(false);
  const [error,        setError]        = useState("");

  useEffect(() => {
    listExportFiles().then(setFiles).catch(() => {});
  }, []);

  async function handleDownload() {
    if (!selAnnotated && !selOutcomes && !selHr) {
      setError("Select at least one file to export.");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const blob = await downloadPowerBI(
        selAnnotated || undefined,
        selOutcomes  || undefined,
        selHr        || undefined,
      );
      const url = URL.createObjectURL(blob);
      const a   = document.createElement("a");
      a.href    = url;
      a.download = "hr_recognition_powerbi.zip";
      a.click();
      URL.revokeObjectURL(url);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Power BI Export</h1>
        <p className="text-sm text-gray-500 mt-1">
          Download a ready-to-import ZIP package containing cleaned CSVs and a setup guide for Microsoft Power BI.
        </p>
      </div>

      {/* File selector + download */}
      <div className="bg-white rounded-xl border border-gray-200 p-5 space-y-4">
        <h2 className="text-sm font-semibold text-gray-700">Select Files to Include</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">Awards Annotated CSV</label>
            <select
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
              value={selAnnotated}
              onChange={(e) => setSelAnnotated(e.target.value)}
            >
              <option value="">— optional —</option>
              {(files?.annotated ?? []).map((f) => (
                <option key={f.path} value={f.path}>{f.filename} ({f.size_kb} KB)</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">Outcomes CSV</label>
            <select
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
              value={selOutcomes}
              onChange={(e) => setSelOutcomes(e.target.value)}
            >
              <option value="">— optional —</option>
              {(files?.outcomes ?? []).map((f) => (
                <option key={f.path} value={f.path}>{f.filename} ({f.size_kb} KB)</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">HR Employees CSV</label>
            <select
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm"
              value={selHr}
              onChange={(e) => setSelHr(e.target.value)}
            >
              <option value="">— optional —</option>
              {(files?.hr ?? []).map((f) => (
                <option key={f.path} value={f.path}>{f.filename} ({f.size_kb} KB)</option>
              ))}
            </select>
          </div>
        </div>

        {error && (
          <p className="text-sm text-red-600">{error}</p>
        )}

        <button
          onClick={handleDownload}
          disabled={loading}
          className="flex items-center gap-2 px-6 py-2.5 bg-indigo-600 text-white rounded-lg text-sm font-medium hover:bg-indigo-700 disabled:opacity-50 transition-colors"
        >
          {loading ? (
            <span className="animate-spin text-base">⏳</span>
          ) : (
            <span>⬇</span>
          )}
          {loading ? "Building ZIP…" : "Download Power BI Package (.zip)"}
        </button>

        <p className="text-xs text-gray-400">
          The ZIP includes your selected CSVs plus a README.txt with step-by-step Power BI setup instructions.
        </p>
      </div>

      {/* Setup tips */}
      <div>
        <h2 className="text-sm font-semibold text-gray-700 mb-3">Power BI Setup Guide</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {TIPS.map((t) => (
            <div key={t.title} className="bg-white rounded-xl border border-gray-200 p-4 space-y-1">
              <p className="text-base">{t.icon} <span className="font-semibold text-gray-800 text-sm">{t.title}</span></p>
              <p className="text-xs text-gray-500">{t.body}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Recommended visuals */}
      <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
        <div className="px-5 py-3 border-b border-gray-100">
          <h2 className="text-sm font-semibold text-gray-700">Recommended Power BI Visuals</h2>
        </div>
        <table className="min-w-full text-sm">
          <thead>
            <tr className="bg-gray-50 text-xs text-gray-500 uppercase">
              <th className="px-4 py-2 text-left">Visual Name</th>
              <th className="px-4 py-2 text-left">Chart Type</th>
              <th className="px-4 py-2 text-left">Key Fields</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {VISUALS.map((v) => (
              <tr key={v.name} className="hover:bg-gray-50">
                <td className="px-4 py-2 font-medium">{v.name}</td>
                <td className="px-4 py-2 text-gray-500">{v.type}</td>
                <td className="px-4 py-2 text-gray-500 text-xs">{v.fields}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
