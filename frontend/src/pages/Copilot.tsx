import { useEffect, useState, useCallback } from 'react'
import {
  PenLine, BookOpen, Users, FileText,
  Loader2, Copy, Check, RefreshCw, AlertTriangle,
} from 'lucide-react'
import {
  getCopilotFiles, getDepartments, ghostWrite, explainMsg,
  getTeamView, generateReport,
  type CopilotFiles, type TeamViewResponse, type ReportResponse,
} from '../api/copilot'
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell,
} from 'recharts'

// ── palette ───────────────────────────────────────────────────────────────────
const PALETTE = ['#6366f1','#f59e0b','#10b981','#ef4444','#3b82f6','#a855f7','#ec4899','#14b8a6']

// ── helpers ───────────────────────────────────────────────────────────────────
function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false)
  const copy = () => {
    navigator.clipboard.writeText(text)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }
  return (
    <button type="button" onClick={copy}
      className="flex items-center gap-1 text-xs px-2 py-1 rounded border border-gray-300 hover:bg-gray-50 text-gray-600">
      {copied ? <><Check size={11} className="text-green-600" /> Copied</> : <><Copy size={11} /> Copy</>}
    </button>
  )
}

function FileSelect({ files, value, onChange, placeholder = '— select annotated CSV —' }: {
  files: { filename: string; path: string }[]
  value: string; onChange: (v: string) => void; placeholder?: string
}) {
  return (
    <select value={value} onChange={e => onChange(e.target.value)}
      className="text-sm border border-gray-300 rounded-lg px-3 py-1.5 bg-white focus:outline-none focus:ring-2 focus:ring-brand-500">
      <option value="">{placeholder}</option>
      {files.map(f => <option key={f.path} value={f.path}>{f.filename}</option>)}
    </select>
  )
}

// ── Tab 1: Ghost-Writer ───────────────────────────────────────────────────────
function GhostWriterTab({ files }: { files: CopilotFiles }) {
  const [form, setForm] = useState({
    employee_name: '', employee_role: '', department: '',
    what_they_did: '', tone: 'warm' as const, target_category: '',
  })
  const [result, setResult] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError]   = useState('')

  const set = (k: string, v: string) => setForm(f => ({ ...f, [k]: v }))

  const allCategories = Array.from(new Set(
    files.annotated.flatMap(() => [])  // populated via taxonomy if desired
  ))

  const handleSubmit = async () => {
    if (!form.employee_name.trim() || !form.what_they_did.trim()) return
    setLoading(true); setError(''); setResult('')
    try {
      const res = await ghostWrite({ ...form })
      setResult(res.data.message)
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Generation failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="grid grid-cols-2 gap-6">
      {/* Left: form */}
      <div className="space-y-4">
        <div className="bg-purple-50 border border-purple-200 rounded-xl p-3 text-sm text-purple-800">
          Describe what an employee did and let the Copilot draft a polished recognition message for you.
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">Employee Name *</label>
            <input value={form.employee_name} onChange={e => set('employee_name', e.target.value)}
              placeholder="e.g. Sarah Chen"
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500" />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">Role / Title *</label>
            <input value={form.employee_role} onChange={e => set('employee_role', e.target.value)}
              placeholder="e.g. Software Engineer"
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500" />
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">Department</label>
            <input value={form.department} onChange={e => set('department', e.target.value)}
              placeholder="e.g. Engineering"
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500" />
          </div>
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">Tone</label>
            <select value={form.tone} onChange={e => set('tone', e.target.value)}
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500">
              <option value="warm">Warm & Personal</option>
              <option value="formal">Professional & Formal</option>
              <option value="enthusiastic">Enthusiastic</option>
              <option value="concise">Concise (2 sentences)</option>
            </select>
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-gray-600 mb-1">Category (optional)</label>
          <input value={form.target_category} onChange={e => set('target_category', e.target.value)}
            placeholder="e.g. Innovation & Problem Solving"
            className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500" />
        </div>

        <div>
          <label className="block text-xs font-medium text-gray-600 mb-1">What did they do? *</label>
          <textarea rows={4} value={form.what_they_did} onChange={e => set('what_they_did', e.target.value)}
            placeholder="Describe the specific action, project, or behaviour you want to recognise…"
            className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-brand-500" />
        </div>

        <button type="button" onClick={handleSubmit}
          disabled={!form.employee_name.trim() || !form.what_they_did.trim() || loading}
          className="flex items-center gap-2 px-5 py-2.5 bg-brand-600 text-white rounded-lg text-sm font-medium hover:bg-brand-700 disabled:opacity-50 w-full justify-center">
          {loading ? <Loader2 size={14} className="animate-spin" /> : <PenLine size={14} />}
          Draft Recognition Message
        </button>

        {error && <p className="text-xs text-red-600">{error}</p>}
      </div>

      {/* Right: output */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide">Generated Message</p>
          {result && <div className="flex gap-2"><CopyButton text={result} />
            <button type="button" onClick={handleSubmit} disabled={loading}
              className="flex items-center gap-1 text-xs px-2 py-1 rounded border border-gray-300 hover:bg-gray-50 text-gray-600 disabled:opacity-50">
              <RefreshCw size={11} /> Regenerate
            </button>
          </div>}
        </div>
        {result
          ? <div className="bg-gradient-to-br from-purple-50 to-indigo-50 border border-purple-200 rounded-xl p-5 text-gray-800 text-sm leading-relaxed min-h-[160px]">
              {result}
            </div>
          : <div className="bg-gray-50 border-2 border-dashed border-gray-200 rounded-xl min-h-[160px] flex items-center justify-center text-sm text-gray-400">
              Your drafted message will appear here
            </div>
        }
        {result && (
          <p className="text-xs text-gray-400">
            Tip: You can edit the message above before using it, or hit Regenerate for a different version.
          </p>
        )}
      </div>
    </div>
  )
}

// ── Tab 2: Explainer ──────────────────────────────────────────────────────────
function ExplainerTab({ files }: { files: CopilotFiles }) {
  const [message, setMessage]  = useState('')
  const [taxPath, setTaxPath]  = useState('')
  const [result, setResult]    = useState<any>(null)
  const [loading, setLoading]  = useState(false)
  const [error, setError]      = useState('')

  const handleExplain = async () => {
    if (!message.trim()) return
    setLoading(true); setError(''); setResult(null)
    try {
      const res = await explainMsg({ message, taxonomy_path: taxPath })
      setResult(res.data)
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Explanation failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-5">
      <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 text-sm text-amber-800">
        Paste any recognition message to understand which taxonomy category it belongs to and why.
        Uses ML for instant prediction + the LLM for a detailed explanation.
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="block text-xs font-medium text-gray-600 mb-1">Recognition Message *</label>
          <textarea rows={5} value={message} onChange={e => setMessage(e.target.value)}
            placeholder="Paste the recognition message here…"
            className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-brand-500" />
        </div>
        <div className="space-y-3">
          <div>
            <label className="block text-xs font-medium text-gray-600 mb-1">Taxonomy file (optional)</label>
            <FileSelect files={files.taxonomies} value={taxPath} onChange={setTaxPath}
              placeholder="— use any available taxonomy —" />
          </div>
          <button type="button" onClick={handleExplain}
            disabled={!message.trim() || loading}
            className="flex items-center gap-2 px-5 py-2.5 bg-brand-600 text-white rounded-lg text-sm font-medium hover:bg-brand-700 disabled:opacity-50 w-full justify-center">
            {loading ? <Loader2 size={14} className="animate-spin" /> : <BookOpen size={14} />}
            Explain This Message
          </button>
        </div>
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}

      {result && (
        <div className="grid grid-cols-2 gap-4">
          {/* ML prediction */}
          {result.ml_prediction && (
            <div className="bg-blue-50 border border-blue-200 rounded-xl p-4">
              <p className="text-xs font-semibold text-blue-700 uppercase tracking-wide mb-2">⚡ ML Prediction (instant)</p>
              <p className="text-sm font-bold text-blue-900">{result.ml_prediction.category}</p>
              <div className="mt-2 h-2 bg-blue-100 rounded-full overflow-hidden">
                <div className="h-full bg-blue-500 rounded-full"
                  style={{ width: `${result.ml_prediction.confidence * 100}%` }} />
              </div>
              <p className="text-xs text-blue-600 mt-1">{(result.ml_prediction.confidence * 100).toFixed(1)}% confidence</p>
            </div>
          )}
          {/* LLM analysis */}
          {result.llm_analysis && (
            <div className="bg-purple-50 border border-purple-200 rounded-xl p-4">
              <p className="text-xs font-semibold text-purple-700 uppercase tracking-wide mb-2">🧠 LLM Analysis</p>
              {result.llm_analysis.category && (
                <p className="text-sm font-bold text-purple-900">{result.llm_analysis.category}
                  {result.llm_analysis.subcategory && <span className="font-normal text-purple-600"> › {result.llm_analysis.subcategory}</span>}
                </p>
              )}
              {result.llm_analysis.explanation && (
                <p className="text-xs text-purple-700 mt-2 leading-relaxed">{result.llm_analysis.explanation}</p>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  )
}

// ── Tab 3: Team View ──────────────────────────────────────────────────────────
function TeamViewTab({ files }: { files: CopilotFiles }) {
  const [file, setFile]         = useState('')
  const [dept, setDept]         = useState('')
  const [depts, setDepts]       = useState<string[]>([])
  const [data, setData]         = useState<TeamViewResponse | null>(null)
  const [loading, setLoading]   = useState(false)
  const [error, setError]       = useState('')

  const loadDepts = useCallback(async (f: string) => {
    try { const r = await getDepartments(f); setDepts(r.data.departments) }
    catch { setDepts([]) }
  }, [])

  const loadTeam = useCallback(async (f: string, d: string) => {
    if (!f) return
    setLoading(true); setError('')
    try { const r = await getTeamView(f, d); setData(r.data) }
    catch (e: any) { setError(e?.response?.data?.detail || 'Failed to load') }
    finally { setLoading(false) }
  }, [])

  useEffect(() => { if (file) { setDept(''); setDepts([]); loadDepts(file) } }, [file, loadDepts])
  useEffect(() => { if (file) loadTeam(file, dept) }, [file, dept, loadTeam])

  return (
    <div className="space-y-5">
      <div className="bg-green-50 border border-green-200 rounded-xl p-3 text-sm text-green-800">
        See how recognition is distributed across your team — who's been celebrated recently,
        who may be overlooked, and what categories are missing.
      </div>

      <div className="flex items-center gap-3 flex-wrap">
        <FileSelect files={files.annotated} value={file} onChange={v => { setFile(v); setData(null) }} />
        {depts.length > 0 && (
          <select value={dept} onChange={e => setDept(e.target.value)}
            className="text-sm border border-gray-300 rounded-lg px-3 py-1.5 bg-white focus:outline-none focus:ring-2 focus:ring-brand-500">
            <option value="">All Departments</option>
            {depts.map(d => <option key={d} value={d}>{d}</option>)}
          </select>
        )}
        {loading && <span className="flex items-center gap-1.5 text-sm text-gray-500"><Loader2 size={14} className="animate-spin" />Loading…</span>}
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}

      {data && (
        <div className="space-y-5">
          {/* KPI row */}
          <div className="grid grid-cols-4 gap-3">
            {[
              { label: 'Total Employees', value: data.overview.total_employees },
              { label: 'Recognised', value: `${data.overview.recognised} (${data.overview.coverage_pct}%)` },
              { label: 'Overlooked 90d', value: data.overview.overlooked_count, warn: data.overview.overlooked_count > 0 },
              { label: 'Top Category', value: data.overview.most_common_category },
            ].map(k => (
              <div key={k.label} className={`rounded-xl border p-3 ${k.warn ? 'bg-red-50 border-red-200' : 'bg-white border-gray-200'}`}>
                <p className="text-xs text-gray-500 mb-0.5">{k.label}</p>
                <p className={`text-lg font-bold ${k.warn ? 'text-red-700' : 'text-gray-900'}`}>{k.value}</p>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-2 gap-5">
            {/* Category chart */}
            <div className="bg-white border border-gray-200 rounded-xl p-4">
              <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-3">Category Breakdown</p>
              <ResponsiveContainer width="100%" height={180}>
                <BarChart data={data.category_breakdown} layout="vertical" margin={{ left: 8 }}>
                  <XAxis type="number" hide />
                  <YAxis type="category" dataKey="category" width={140} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(v: any) => [`${v} awards`]} />
                  <Bar dataKey="count" radius={[0, 4, 4, 0]}>
                    {data.category_breakdown.map((_, i) => <Cell key={i} fill={PALETTE[i % PALETTE.length]} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>

            {/* Overlooked */}
            <div className="bg-white border border-gray-200 rounded-xl p-4">
              <p className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-3">
                <AlertTriangle size={12} className="inline text-orange-500 mr-1" />
                Not Recognised in 90+ Days
              </p>
              {data.overlooked.length === 0
                ? <p className="text-sm text-green-600">Everyone has been recognised recently 🎉</p>
                : <div className="space-y-1.5">
                    {data.overlooked.slice(0, 8).map((e, i) => (
                      <div key={i} className="flex items-center justify-between text-sm">
                        <span className="text-gray-700">{e.name}</span>
                        <span className="text-xs text-orange-600 font-medium">{e.days_since_last}d ago</span>
                      </div>
                    ))}
                  </div>
              }
            </div>
          </div>

          {/* Missing categories */}
          {data.missing_categories.length > 0 && (
            <div className="bg-amber-50 border border-amber-200 rounded-xl p-4">
              <p className="text-xs font-semibold text-amber-700 mb-2">Categories with 0 awards in this team</p>
              <div className="flex flex-wrap gap-2">
                {data.missing_categories.map(c => (
                  <span key={c} className="text-xs px-2 py-0.5 bg-amber-100 text-amber-800 rounded-full">{c}</span>
                ))}
              </div>
            </div>
          )}

          {/* Employee table */}
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="bg-gray-50 text-xs text-gray-500 uppercase tracking-wide text-left">
                  <th className="px-3 py-2">Employee</th>
                  <th className="px-3 py-2">Department</th>
                  <th className="px-3 py-2 text-right">Total</th>
                  <th className="px-3 py-2 text-right">Last 90d</th>
                  <th className="px-3 py-2 text-right">Days Since</th>
                  <th className="px-3 py-2">Top Category</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100">
                {data.employees.map((e, i) => (
                  <tr key={i} className={e.is_overlooked ? 'bg-red-50 hover:bg-red-100' : 'hover:bg-gray-50'}>
                    <td className="px-3 py-2 font-medium text-gray-800">{e.name}</td>
                    <td className="px-3 py-2 text-gray-500 text-xs">{e.department}</td>
                    <td className="px-3 py-2 text-right">{e.total_awards}</td>
                    <td className="px-3 py-2 text-right">{e.recent_awards}</td>
                    <td className={`px-3 py-2 text-right font-medium ${e.days_since_last > 90 ? 'text-red-600' : 'text-gray-600'}`}>
                      {e.days_since_last}d
                    </td>
                    <td className="px-3 py-2">
                      <span className="text-xs px-2 py-0.5 bg-indigo-100 text-indigo-700 rounded-full">{e.top_category}</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}

// ── Tab 4: Report Generator ───────────────────────────────────────────────────
function ReportTab({ files }: { files: CopilotFiles }) {
  const [file, setFile]       = useState('')
  const [dept, setDept]       = useState('')
  const [depts, setDepts]     = useState<string[]>([])
  const [period, setPeriod]   = useState('')
  const [result, setResult]   = useState<ReportResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError]     = useState('')

  useEffect(() => {
    if (!file) return
    getDepartments(file).then(r => setDepts(r.data.departments)).catch(() => setDepts([]))
  }, [file])

  const handleGenerate = async () => {
    if (!file) return
    setLoading(true); setError(''); setResult(null)
    try {
      const r = await generateReport({ file, department: dept, period_label: period })
      setResult(r.data)
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Report generation failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-5">
      <div className="bg-teal-50 border border-teal-200 rounded-xl p-3 text-sm text-teal-800">
        Generate an executive recognition report for any department — key findings, patterns,
        and 3 specific recommendations. Powered by the LLM.
      </div>

      <div className="flex items-center gap-3 flex-wrap">
        <FileSelect files={files.annotated} value={file} onChange={v => { setFile(v); setResult(null) }} />
        {depts.length > 0 && (
          <select value={dept} onChange={e => setDept(e.target.value)}
            className="text-sm border border-gray-300 rounded-lg px-3 py-1.5 bg-white focus:outline-none focus:ring-2 focus:ring-brand-500">
            <option value="">All Departments</option>
            {depts.map(d => <option key={d} value={d}>{d}</option>)}
          </select>
        )}
        <input value={period} onChange={e => setPeriod(e.target.value)}
          placeholder="Period label (optional, e.g. Q1 2025)"
          className="text-sm border border-gray-300 rounded-lg px-3 py-1.5 focus:outline-none focus:ring-2 focus:ring-brand-500" />
        <button type="button" onClick={handleGenerate}
          disabled={!file || loading}
          className="flex items-center gap-2 px-5 py-2 bg-brand-600 text-white rounded-lg text-sm font-medium hover:bg-brand-700 disabled:opacity-50">
          {loading ? <Loader2 size={14} className="animate-spin" /> : <FileText size={14} />}
          Generate Report
        </button>
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}
      {loading && <p className="text-sm text-gray-500">Writing report… this may take 10–15s.</p>}

      {result && (
        <div className="space-y-4">
          {/* Header */}
          <div className="flex items-start justify-between">
            <div>
              <h3 className="font-bold text-gray-900">
                Recognition Report — {result.department}
              </h3>
              <p className="text-xs text-gray-500 mt-0.5">{result.period}</p>
            </div>
            <CopyButton text={`Recognition Report — ${result.department}\n${result.period}\n\n${result.report}`} />
          </div>

          {/* KPI strip */}
          <div className="grid grid-cols-4 gap-3">
            {[
              { label: 'Employees', value: result.stats.total_employees },
              { label: 'Recognised', value: `${result.stats.recognised} (${result.stats.coverage_pct}%)` },
              { label: 'Overlooked', value: result.stats.overlooked_count },
              { label: 'Top Category', value: result.stats.most_common_category },
            ].map(k => (
              <div key={k.label} className="bg-gray-50 border border-gray-200 rounded-xl p-3">
                <p className="text-xs text-gray-500 mb-0.5">{k.label}</p>
                <p className="text-sm font-bold text-gray-900">{k.value}</p>
              </div>
            ))}
          </div>

          {/* Report body */}
          <div className="bg-white border border-gray-200 rounded-xl p-6">
            {result.report.split('\n\n').map((para, i) => (
              <p key={i} className="text-sm text-gray-700 leading-relaxed mb-4 last:mb-0">{para}</p>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

// ── Main page ─────────────────────────────────────────────────────────────────
const TABS = [
  { id: 'ghostwrite', label: 'Ghost-Writer',   icon: PenLine   },
  { id: 'explainer',  label: 'Explainer',       icon: BookOpen  },
  { id: 'teamview',   label: 'Team View',        icon: Users     },
  { id: 'report',     label: 'Report Generator', icon: FileText  },
] as const
type TabId = typeof TABS[number]['id']

export default function Copilot() {
  const [tab, setTab]     = useState<TabId>('ghostwrite')
  const [files, setFiles] = useState<CopilotFiles>({ annotated: [], taxonomies: [] })

  useEffect(() => {
    getCopilotFiles().then(r => setFiles(r.data)).catch(() => {})
  }, [])

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">Manager Copilot</h2>
        <p className="text-sm text-gray-500 mt-1">
          LLM-powered assistant for writing, understanding, and acting on employee recognition.
        </p>
      </div>

      {files.annotated.length === 0 && (
        <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 text-sm text-amber-800">
          No annotated CSV files found. Run the annotation pipeline first, or check{' '}
          <code className="font-mono text-xs">output/</code> or{' '}
          <code className="font-mono text-xs">tests/data/</code>.
          Ghost-Writer works without a file — the other tabs need one.
        </div>
      )}

      {/* Tab bar */}
      <div className="flex gap-1 bg-gray-100 p-1 rounded-xl w-fit">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button key={id} type="button" onClick={() => setTab(id)}
            className={`flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
              tab === id ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-500 hover:text-gray-700'
            }`}>
            <Icon size={14} />{label}
          </button>
        ))}
      </div>

      <div className="bg-white rounded-xl border border-gray-200 p-6">
        {tab === 'ghostwrite' && <GhostWriterTab files={files} />}
        {tab === 'explainer'  && <ExplainerTab  files={files} />}
        {tab === 'teamview'   && <TeamViewTab   files={files} />}
        {tab === 'report'     && <ReportTab     files={files} />}
      </div>
    </div>
  )
}
