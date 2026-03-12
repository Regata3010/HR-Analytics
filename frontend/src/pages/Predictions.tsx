import { useEffect, useState, useCallback } from 'react'
import {
  ScatterChart, Scatter, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell,
} from 'recharts'
import {
  Brain, AlertTriangle, Trophy, Network, Loader2, RefreshCw
} from 'lucide-react'
import {
  listPredictionFiles, predictCategory, retrainModel,
  getAttritionRisk, getHighPerformers, getClusters,
  type AnnotatedFile, type CategoryPrediction,
  type AtRiskEmployee, type HighPerformer, type ClusterPoint,
} from '../api/predictions'

// ── colour palette (10 distinct) ─────────────────────────────────────────────
const PALETTE = [
  '#6366f1','#f59e0b','#10b981','#ef4444','#3b82f6',
  '#a855f7','#ec4899','#14b8a6','#f97316','#84cc16',
]
const colourFor = (() => {
  const map: Record<string, string> = {}
  let idx = 0
  return (label: string) => {
    if (!map[label]) map[label] = PALETTE[idx++ % PALETTE.length]
    return map[label]
  }
})()

// ── File selector ─────────────────────────────────────────────────────────────
function FileSelector({
  files, value, onChange,
}: { files: AnnotatedFile[]; value: string; onChange: (p: string) => void }) {
  return (
    <select
      value={value}
      onChange={e => onChange(e.target.value)}
      className="text-sm border border-gray-300 rounded-lg px-3 py-1.5 bg-white text-gray-700 focus:outline-none focus:ring-2 focus:ring-brand-500"
    >
      <option value="">— select annotated CSV —</option>
      {files.map(f => (
        <option key={f.path} value={f.path}>
          {f.filename} ({f.size_kb} KB)
        </option>
      ))}
    </select>
  )
}

// ── Tab: Category Predictor ───────────────────────────────────────────────────
function CategoryPredictorTab({ files }: { files: AnnotatedFile[] }) {
  const [file, setFile] = useState('')
  const [text, setText] = useState('')
  const [results, setResults] = useState<CategoryPrediction[]>([])
  const [loading, setLoading] = useState(false)
  const [retraining, setRetraining] = useState(false)
  const [error, setError] = useState('')

  const handlePredict = async () => {
    if (!file || !text.trim()) return
    setLoading(true); setError('')
    try {
      const res = await predictCategory(text, file)
      setResults(res.data.predictions)
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Prediction failed')
    } finally {
      setLoading(false)
    }
  }

  const handleRetrain = async () => {
    if (!file) return
    setRetraining(true)
    try { await retrainModel(file) } finally { setRetraining(false) }
  }

  return (
    <div className="space-y-5">
      <div className="bg-blue-50 border border-blue-200 rounded-xl p-4 text-sm text-blue-800">
        <strong>How it works:</strong> A TF-IDF + Logistic Regression model is trained on your
        annotated CSV. Type any recognition message and get instant category predictions without
        calling the LLM.
      </div>

      <div className="flex items-center gap-3 flex-wrap">
        <FileSelector files={files} value={file} onChange={v => { setFile(v); setResults([]) }} />
        {file && (
          <button
            type="button"
            onClick={handleRetrain}
            disabled={retraining}
            className="flex items-center gap-1.5 text-xs px-3 py-1.5 border border-gray-300 rounded-lg hover:bg-gray-50 disabled:opacity-50"
          >
            {retraining ? <Loader2 size={12} className="animate-spin" /> : <RefreshCw size={12} />}
            Retrain
          </button>
        )}
      </div>

      <div className="space-y-3">
        <textarea
          rows={4}
          value={text}
          onChange={e => setText(e.target.value)}
          placeholder="Paste a recognition message here…"
          className="w-full border border-gray-300 rounded-lg px-4 py-3 text-sm resize-none focus:outline-none focus:ring-2 focus:ring-brand-500"
        />
        <button
          type="button"
          onClick={handlePredict}
          disabled={!file || !text.trim() || loading}
          className="flex items-center gap-2 px-5 py-2 bg-brand-600 text-white rounded-lg text-sm font-medium hover:bg-brand-700 disabled:opacity-50"
        >
          {loading ? <Loader2 size={14} className="animate-spin" /> : <Brain size={14} />}
          Predict Category
        </button>
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}

      {results.length > 0 && (
        <div className="space-y-2">
          {results.map((r, i) => (
            <div key={i} className="bg-white border border-gray-200 rounded-lg p-3">
              <div className="flex items-center justify-between mb-1.5">
                <span className="text-sm font-medium text-gray-800">{r.category}</span>
                <span className="text-sm font-bold" style={{ color: PALETTE[i] }}>
                  {(r.confidence * 100).toFixed(1)}%
                </span>
              </div>
              <div className="h-2 bg-gray-100 rounded-full overflow-hidden">
                <div
                  className="h-full rounded-full transition-all"
                  style={{ width: `${r.confidence * 100}%`, backgroundColor: PALETTE[i] }}
                />
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

// ── Tab: Attrition Risk ───────────────────────────────────────────────────────
function AttritionRiskTab({ files }: { files: AnnotatedFile[] }) {
  const [file, setFile] = useState('')
  const [data, setData] = useState<AtRiskEmployee[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const load = useCallback(async (f: string) => {
    if (!f) return
    setLoading(true); setError('')
    try {
      const res = await getAttritionRisk(f)
      setData(res.data)
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Failed to load')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { if (file) load(file) }, [file, load])

  return (
    <div className="space-y-5">
      <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-sm text-red-800">
        <strong>Logic:</strong> Employees whose recognition count dropped ≥50% in the last 90 days
        vs the prior 90 days are flagged as at-risk. A sudden drop in peer recognition is a leading
        indicator of disengagement.
      </div>

      <FileSelector files={files} value={file} onChange={v => { setFile(v); setData([]) }} />

      {loading && <div className="flex items-center gap-2 text-sm text-gray-500"><Loader2 size={14} className="animate-spin" /> Analysing…</div>}
      {error && <p className="text-sm text-red-600">{error}</p>}

      {data.length === 0 && !loading && file && (
        <p className="text-sm text-gray-500">No at-risk employees found (good sign!).</p>
      )}

      {data.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-gray-50 text-left text-xs text-gray-500 uppercase tracking-wide">
                <th className="px-3 py-2">Employee</th>
                <th className="px-3 py-2">Department</th>
                <th className="px-3 py-2 text-right">Prior 90d</th>
                <th className="px-3 py-2 text-right">Recent 90d</th>
                <th className="px-3 py-2 text-right">Drop</th>
                <th className="px-3 py-2">Risk Level</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {data.map((r, i) => {
                const risk = r.drop_pct >= 100 ? 'Critical' : r.drop_pct >= 75 ? 'High' : 'Moderate'
                const riskColor = risk === 'Critical' ? 'text-red-700 bg-red-100' : risk === 'High' ? 'text-orange-700 bg-orange-100' : 'text-yellow-700 bg-yellow-100'
                return (
                  <tr key={i} className="hover:bg-gray-50">
                    <td className="px-3 py-2 font-medium text-gray-800">{r.rec_name}</td>
                    <td className="px-3 py-2 text-gray-500">{r.rec_department_name}</td>
                    <td className="px-3 py-2 text-right">{r.prior_count}</td>
                    <td className="px-3 py-2 text-right">{r.recent_count}</td>
                    <td className="px-3 py-2 text-right font-bold text-red-600">-{r.drop_pct}%</td>
                    <td className="px-3 py-2">
                      <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${riskColor}`}>
                        {risk}
                      </span>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

// ── Tab: High Performers ──────────────────────────────────────────────────────
function HighPerformersTab({ files }: { files: AnnotatedFile[] }) {
  const [file, setFile] = useState('')
  const [data, setData] = useState<HighPerformer[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const load = useCallback(async (f: string) => {
    setLoading(true); setError('')
    try {
      const res = await getHighPerformers(f)
      setData(res.data)
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Failed to load')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { if (file) load(file) }, [file, load])

  return (
    <div className="space-y-5">
      <div className="bg-green-50 border border-green-200 rounded-xl p-4 text-sm text-green-800">
        <strong>Score formula:</strong> Normalised award frequency (45%) + category diversity (35%)
        + average award value (20%). Rewards consistently recognised, well-rounded contributors.
      </div>

      <FileSelector files={files} value={file} onChange={v => { setFile(v); setData([]) }} />

      {loading && <div className="flex items-center gap-2 text-sm text-gray-500"><Loader2 size={14} className="animate-spin" /> Ranking…</div>}
      {error && <p className="text-sm text-red-600">{error}</p>}

      {data.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="bg-gray-50 text-left text-xs text-gray-500 uppercase tracking-wide">
                <th className="px-3 py-2">#</th>
                <th className="px-3 py-2">Employee</th>
                <th className="px-3 py-2">Department</th>
                <th className="px-3 py-2 text-right">Awards</th>
                <th className="px-3 py-2 text-right">Categories</th>
                <th className="px-3 py-2">Top Category</th>
                <th className="px-3 py-2 text-right">Score</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100">
              {data.map((r, i) => (
                <tr key={i} className="hover:bg-gray-50">
                  <td className="px-3 py-2">
                    {i === 0 ? '🥇' : i === 1 ? '🥈' : i === 2 ? '🥉' : <span className="text-gray-400 text-xs">{i + 1}</span>}
                  </td>
                  <td className="px-3 py-2 font-medium text-gray-800">{r.rec_name}</td>
                  <td className="px-3 py-2 text-gray-500 text-xs">{r.rec_department_name}</td>
                  <td className="px-3 py-2 text-right">{r.award_count}</td>
                  <td className="px-3 py-2 text-right">{r.category_diversity}</td>
                  <td className="px-3 py-2">
                    <span className="text-xs px-2 py-0.5 rounded-full bg-purple-100 text-purple-700">
                      {r.top_category}
                    </span>
                  </td>
                  <td className="px-3 py-2 text-right font-bold text-brand-700">
                    {(r.score * 100).toFixed(0)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

// ── Tab: Message Clusters ─────────────────────────────────────────────────────
function MessageClustersTab({ files }: { files: AnnotatedFile[] }) {
  const [file, setFile] = useState('')
  const [points, setPoints] = useState<ClusterPoint[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [activeLabel, setActiveLabel] = useState<string | null>(null)

  const load = useCallback(async (f: string) => {
    setLoading(true); setError(''); setPoints([])
    try {
      const res = await getClusters(f)
      setPoints(res.data.points)
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Clustering failed')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { if (file) load(file) }, [file, load])

  const labels = [...new Set(points.map(p => p.label))]
  const filtered = activeLabel ? points.filter(p => p.label === activeLabel) : points

  return (
    <div className="space-y-5">
      <div className="bg-purple-50 border border-purple-200 rounded-xl p-4 text-sm text-purple-800">
        <strong>How it works:</strong> Recognition messages are embedded using
        sentence-transformers (all-MiniLM-L6-v2), then projected to 2D with UMAP. Each point is
        one award message, coloured by taxonomy category. Falls back to TF-IDF + PCA if
        sentence-transformers is unavailable.
      </div>

      <div className="flex items-center gap-3 flex-wrap">
        <FileSelector files={files} value={file} onChange={v => { setFile(v); setPoints([]) }} />
        {loading && (
          <span className="flex items-center gap-1.5 text-sm text-gray-500">
            <Loader2 size={14} className="animate-spin" />
            Computing embeddings (first run may take ~30s)…
          </span>
        )}
      </div>

      {error && <p className="text-sm text-red-600">{error}</p>}

      {points.length > 0 && (
        <>
          {/* Legend / filter */}
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setActiveLabel(null)}
              className={`text-xs px-2 py-0.5 rounded-full border ${!activeLabel ? 'bg-gray-800 text-white border-gray-800' : 'bg-white text-gray-600 border-gray-300 hover:bg-gray-50'}`}
            >
              All ({points.length})
            </button>
            {labels.map(l => (
              <button
                key={l}
                type="button"
                onClick={() => setActiveLabel(activeLabel === l ? null : l)}
                className={`text-xs px-2 py-0.5 rounded-full border transition-colors ${activeLabel === l ? 'text-white border-transparent' : 'bg-white text-gray-600 border-gray-300 hover:bg-gray-50'}`}
                style={activeLabel === l ? { backgroundColor: colourFor(l), borderColor: colourFor(l) } : {}}
              >
                <span className="inline-block w-2 h-2 rounded-full mr-1" style={{ backgroundColor: colourFor(l) }} />
                {l}
              </button>
            ))}
          </div>

          <div className="bg-white border border-gray-200 rounded-xl p-2" style={{ height: 480 }}>
            <ResponsiveContainer width="100%" height="100%">
              <ScatterChart margin={{ top: 10, right: 10, bottom: 10, left: 10 }}>
                <XAxis type="number" dataKey="x" hide />
                <YAxis type="number" dataKey="y" hide />
                <Tooltip
                  cursor={{ strokeDasharray: '3 3' }}
                  content={({ payload }) => {
                    if (!payload?.length) return null
                    const d = payload[0].payload as ClusterPoint
                    return (
                      <div className="bg-white border border-gray-200 rounded-lg shadow-lg p-3 max-w-xs text-xs">
                        <p className="font-semibold text-gray-700 mb-1" style={{ color: colourFor(d.label) }}>{d.label}</p>
                        <p className="text-gray-600 leading-relaxed">{d.message}</p>
                      </div>
                    )
                  }}
                />
                <Scatter data={filtered} isAnimationActive={false}>
                  {filtered.map((p, i) => (
                    <Cell key={i} fill={colourFor(p.label)} fillOpacity={0.7} />
                  ))}
                </Scatter>
              </ScatterChart>
            </ResponsiveContainer>
          </div>
          <p className="text-xs text-gray-400 text-center">
            {filtered.length} messages shown · Hover a point for the recognition message
          </p>
        </>
      )}
    </div>
  )
}

// ── Main page ─────────────────────────────────────────────────────────────────
const TABS = [
  { id: 'predict', label: 'Category Predictor', icon: Brain },
  { id: 'attrition', label: 'Attrition Risk', icon: AlertTriangle },
  { id: 'performers', label: 'High Performers', icon: Trophy },
  { id: 'clusters', label: 'Message Clusters', icon: Network },
] as const

type TabId = typeof TABS[number]['id']

export default function Predictions() {
  const [tab, setTab] = useState<TabId>('predict')
  const [files, setFiles] = useState<AnnotatedFile[]>([])

  useEffect(() => {
    listPredictionFiles().then(r => setFiles(r.data)).catch(() => {})
  }, [])

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">Predictions & Risk Signals</h2>
        <p className="text-sm text-gray-500 mt-1">
          ML-powered insights trained on your annotated HR recognition data.
        </p>
      </div>

      {files.length === 0 && (
        <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 text-sm text-amber-800">
          No annotated CSV files found. Run the annotation pipeline first, or check that annotated
          files exist in <code className="font-mono text-xs">output/</code> or{' '}
          <code className="font-mono text-xs">tests/data/</code>.
        </div>
      )}

      {/* Tab bar */}
      <div className="flex gap-1 bg-gray-100 p-1 rounded-xl w-fit">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={`flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
              tab === id ? 'bg-white text-gray-900 shadow-sm' : 'text-gray-500 hover:text-gray-700'
            }`}
          >
            <Icon size={14} />
            {label}
          </button>
        ))}
      </div>

      {/* Tab content */}
      <div className="bg-white rounded-xl border border-gray-200 p-6">
        {tab === 'predict' && <CategoryPredictorTab files={files} />}
        {tab === 'attrition' && <AttritionRiskTab files={files} />}
        {tab === 'performers' && <HighPerformersTab files={files} />}
        {tab === 'clusters' && <MessageClustersTab files={files} />}
      </div>
    </div>
  )
}
