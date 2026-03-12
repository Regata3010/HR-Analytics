import { useState } from "react";

const CONNECTORS = [
  {
    id: "workday",
    name: "Workday",
    category: "HRIS",
    initials: "WD",
    colour: "bg-blue-600",
    connected: true,
    lastSync: "2025-01-15 09:30 UTC",
    fields: [
      { source: "Worker_ID",         target: "emp_id" },
      { source: "Full_Name",         target: "name" },
      { source: "Job_Title",         target: "job_title" },
      { source: "Cost_Center_Name",  target: "department_name" },
      { source: "Business_Unit",     target: "business_unit_name" },
      { source: "Hire_Date",         target: "hire_date" },
      { source: "Pay_Grade",         target: "salary_band" },
    ],
  },
  {
    id: "bamboohr",
    name: "BambooHR",
    category: "HRIS",
    initials: "BB",
    colour: "bg-green-600",
    connected: true,
    lastSync: "2025-01-14 18:00 UTC",
    fields: [
      { source: "employeeNumber",   target: "emp_id" },
      { source: "displayName",      target: "name" },
      { source: "jobTitle",         target: "job_title" },
      { source: "department",       target: "department_name" },
      { source: "location",         target: "location" },
      { source: "hireDate",         target: "hire_date" },
      { source: "employmentStatus", target: "employment_type" },
    ],
  },
  {
    id: "adp",
    name: "ADP Workforce Now",
    category: "Payroll / HRIS",
    initials: "ADP",
    colour: "bg-red-600",
    connected: false,
    lastSync: null,
    fields: [
      { source: "AssociateOID",      target: "emp_id" },
      { source: "LegalName",         target: "name" },
      { source: "JobTitle",          target: "job_title" },
      { source: "HomeOrganization",  target: "department_name" },
      { source: "PayGrade",          target: "salary_band" },
      { source: "OriginalHireDate",  target: "hire_date" },
    ],
  },
  {
    id: "slack",
    name: "Slack",
    category: "Messaging",
    initials: "SL",
    colour: "bg-purple-600",
    connected: true,
    lastSync: "2025-01-15 10:00 UTC",
    fields: [
      { source: "user.id",           target: "slack_user_id" },
      { source: "user.real_name",    target: "name" },
      { source: "user.email",        target: "email" },
      { source: "user.title",        target: "job_title" },
    ],
  },
  {
    id: "teams",
    name: "Microsoft Teams",
    category: "Messaging",
    initials: "MS",
    colour: "bg-indigo-700",
    connected: false,
    lastSync: null,
    fields: [
      { source: "id",                target: "ms_user_id" },
      { source: "displayName",       target: "name" },
      { source: "mail",              target: "email" },
      { source: "jobTitle",          target: "job_title" },
      { source: "department",        target: "department_name" },
    ],
  },
  {
    id: "sap",
    name: "SAP SuccessFactors",
    category: "HRIS",
    initials: "SAP",
    colour: "bg-sky-600",
    connected: false,
    lastSync: null,
    fields: [
      { source: "userId",            target: "emp_id" },
      { source: "firstName + lastName", target: "name" },
      { source: "position.title",    target: "job_title" },
      { source: "department.name",   target: "department_name" },
      { source: "jobLevel",          target: "salary_band" },
      { source: "startDate",         target: "hire_date" },
    ],
  },
];

function StatusBadge({ connected }: { connected: boolean }) {
  return connected ? (
    <span className="flex items-center gap-1 text-xs font-medium text-green-700 bg-green-50 border border-green-200 px-2 py-0.5 rounded-full">
      <span className="w-1.5 h-1.5 rounded-full bg-green-500 animate-pulse" />
      Connected
    </span>
  ) : (
    <span className="flex items-center gap-1 text-xs font-medium text-gray-500 bg-gray-100 border border-gray-200 px-2 py-0.5 rounded-full">
      <span className="w-1.5 h-1.5 rounded-full bg-gray-400" />
      Not Connected
    </span>
  );
}

export default function HrisConnector() {
  const [expanded, setExpanded] = useState<string | null>(null);

  return (
    <div className="p-6 space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">HRIS Connector Hub</h1>
        <p className="text-sm text-gray-500 mt-1">
          Connect your HR systems to automatically sync employee data with the Recognition Platform.
          Field mappings show how source columns map to the internal data model.
        </p>
      </div>

      {/* Stat strip */}
      <div className="grid grid-cols-3 gap-4">
        {[
          { label: "Total Connectors", value: CONNECTORS.length },
          { label: "Connected",        value: CONNECTORS.filter((c) => c.connected).length, colour: "text-green-600" },
          { label: "Awaiting Setup",   value: CONNECTORS.filter((c) => !c.connected).length, colour: "text-amber-500" },
        ].map(({ label, value, colour }) => (
          <div key={label} className="bg-white rounded-xl border border-gray-200 p-4 text-center">
            <p className="text-xs text-gray-500 mb-1">{label}</p>
            <p className={`text-3xl font-bold ${colour ?? "text-gray-900"}`}>{value}</p>
          </div>
        ))}
      </div>

      {/* Connector cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {CONNECTORS.map((c) => (
          <div key={c.id} className="bg-white rounded-xl border border-gray-200 overflow-hidden">
            {/* Card header */}
            <div className="flex items-center gap-3 p-4">
              <div className={`w-10 h-10 rounded-lg ${c.colour} flex items-center justify-center text-white text-xs font-bold shrink-0`}>
                {c.initials}
              </div>
              <div className="flex-1 min-w-0">
                <p className="font-semibold text-gray-900 text-sm">{c.name}</p>
                <p className="text-xs text-gray-400">{c.category}</p>
              </div>
              <StatusBadge connected={c.connected} />
            </div>

            {/* Last sync */}
            <div className="px-4 pb-3 text-xs text-gray-500">
              {c.lastSync
                ? <span>Last sync: <span className="font-medium text-gray-700">{c.lastSync}</span></span>
                : <span className="italic">Never synced</span>
              }
            </div>

            {/* Field mapping toggle */}
            <div className="border-t border-gray-100">
              <button
                onClick={() => setExpanded(expanded === c.id ? null : c.id)}
                className="w-full text-left px-4 py-2 text-xs font-medium text-indigo-600 hover:bg-indigo-50 transition-colors flex items-center justify-between"
              >
                <span>Field Mappings ({c.fields.length})</span>
                <span>{expanded === c.id ? "▲" : "▼"}</span>
              </button>

              {expanded === c.id && (
                <div className="px-4 pb-4">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="text-gray-400 border-b border-gray-100">
                        <th className="text-left py-1 font-medium">Source Field</th>
                        <th className="text-left py-1 font-medium pl-2">→ Internal Field</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-gray-50">
                      {c.fields.map((f) => (
                        <tr key={f.source}>
                          <td className="py-1 font-mono text-gray-600">{f.source}</td>
                          <td className="py-1 pl-2 font-mono text-indigo-700">{f.target}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            {/* Connect / Configure button */}
            <div className="px-4 pb-4 pt-2">
              <button
                className={`w-full py-1.5 rounded-lg text-xs font-medium transition-colors ${
                  c.connected
                    ? "bg-gray-100 text-gray-600 hover:bg-gray-200"
                    : "bg-indigo-600 text-white hover:bg-indigo-700"
                }`}
              >
                {c.connected ? "Configure" : "Connect"}
              </button>
            </div>
          </div>
        ))}
      </div>

      {/* Info banner */}
      <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 text-sm text-amber-800">
        <strong>Demo Mode:</strong> This is a UI mockup. No live API calls are made. In production, each connector
        would use OAuth 2.0 or API key authentication and sync data via scheduled jobs (e.g., daily at 02:00 UTC).
      </div>
    </div>
  );
}
