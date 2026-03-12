import { useCallback, useEffect, useRef, useState } from 'react'
import { useDropzone } from 'react-dropzone'
import {
  Upload, Play, RefreshCw, Download, CheckCircle,
  XCircle, Clock, Loader2, ChevronDown, ChevronUp, Settings, StopCircle
} from 'lucide-react'
import {
  uploadCSV, listUploads, listTaxonomies,
  runTaxonomy, runAnnotation, listRuns, getRunLog, downloadResult,
  cancelRun, getSettings, updateSettings,
  type PipelineRun, type UploadedFile, type TaxonomyFile, type LLMSettings,
} from '../api/pipeline'

// ── helpers ──────────────────────────────────────────────────────────────────
const statusIcon = (s: string) => {
  if (s === 'done') return <CheckCircle size={14} className="text-green-500" />
  if (s === 'failed') return <XCircle size={14} className="text-red-500" />
  if (s === 'cancelled') return <StopCircle size={14} className="text-orange-500" />
  if (s === 'running') return <Loader2 size={14} className="text-blue-500 animate-spin" />
  return <Clock size={14} className="text-gray-400" />
}

const statusBadge = (s: string) => {
  const base = 'inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium'
  const styles: Record<string, string> = {
    done: 'bg-green-100 text-green-700',
    failed: 'bg-red-100 text-red-700',
    running: 'bg-blue-100 text-blue-700',
    pending: 'bg-gray-100 text-gray-600',
    cancelled: 'bg-orange-100 text-orange-700',
  }
  return (
    <span className={`${base} ${styles[s] ?? styles.pending}`}>
      {statusIcon(s)} {s}
    </span>
  )
}

// ── sub-components ────────────────────────────────────────────────────────────
function LogDrawer({ runId, open }: { runId: number; open: boolean }) {
  const [log, setLog] = useState('')
  const [status, setStatus] = useState('')
  const ref = useRef<HTMLPreElement>(null)

  useEffect(() => {
    if (!open) return
    const fetch = async () => {
      const res = await getRunLog(runId)
      setLog(res.data.log)
      setStatus(res.data.status)
    }
    fetch()
    const interval = setInterval(() => {
      if (status === 'done' || status === 'failed') { clearInterval(interval); return }
      fetch()
    }, 3000)
    return () => clearInterval(interval)
  }, [open, runId, status])

  useEffect(() => {
    if (ref.current) ref.current.scrollTop = ref.current.scrollHeight
  }, [log])

  if (!open) return null
  return (
    <pre
      ref={ref}
      className="mt-2 bg-gray-900 text-green-400 text-xs p-3 rounded-lg max-h-48 overflow-auto whitespace-pre-wrap"
    >
      {log || 'Waiting for logs...'}
    </pre>
  )
}

function RunRow({ run, onRefresh }: { run: PipelineRun; onRefresh: () => void }) {
  const [open, setOpen] = useState(false)
  const [cancelling, setCancelling] = useState(false)

  useEffect(() => {
    if (run.status !== 'running' && run.status !== 'pending') return
    const t = setInterval(onRefresh, 4000)
    return () => clearInterval(t)
  }, [run.status, onRefresh])

  const handleCancel = async () => {
    if (!confirm('Cancel this run?')) return
    setCancelling(true)
    try {
      await cancelRun(run.id)
      onRefresh()
    } catch {
      alert('Failed to cancel run.')
    } finally {
      setCancelling(false)
    }
  }

  return (
    <div className="border border-gray-200 rounded-lg bg-white p-3">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-3 flex-1 min-w-0">
          <span className="text-xs font-mono text-gray-400">#{run.id}</span>
          <span className="text-xs font-medium uppercase tracking-wide text-gray-500">
            {run.run_type}
          </span>
          {statusBadge(run.status)}
          <span className="text-xs text-gray-500 truncate">
            {run.input_file.split('/').pop()}
          </span>
          {run.total_cost !== null && (
            <span className="text-xs text-amber-600 font-medium">${run.total_cost.toFixed(4)}</span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-gray-400">
            {new Date(run.created_at).toLocaleString()}
          </span>
          {(run.status === 'running' || run.status === 'pending') && (
            <button
              type="button"
              onClick={handleCancel}
              disabled={cancelling}
              className="flex items-center gap-1 px-2 py-1 bg-red-50 text-red-600 rounded text-xs hover:bg-red-100 disabled:opacity-50"
            >
              {cancelling ? <Loader2 size={12} className="animate-spin" /> : <StopCircle size={12} />}
              Cancel
            </button>
          )}
          {run.output_file && run.status === 'done' && (
            <a
              href={downloadResult(run.id)}
              className="flex items-center gap-1 px-2 py-1 bg-green-50 text-green-700 rounded text-xs hover:bg-green-100"
            >
              <Download size={12} /> Download
            </a>
          )}
          <button
            type="button"
            onClick={() => setOpen(v => !v)}
            className="p-1 text-gray-400 hover:text-gray-600"
          >
            {open ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
          </button>
        </div>
      </div>
      <LogDrawer runId={run.id} open={open} />
    </div>
  )
}

// ── main page ─────────────────────────────────────────────────────────────────
export default function PipelineHub() {
  const [uploads, setUploads] = useState<UploadedFile[]>([])
  const [taxonomies, setTaxonomies] = useState<TaxonomyFile[]>([])
  const [runs, setRuns] = useState<PipelineRun[]>([])
  const [uploading, setUploading] = useState(false)
  const [activeTab, setActiveTab] = useState<'taxonomy' | 'annotation'>('taxonomy')

  // LLM settings panel
  const [llmSettings, setLlmSettings] = useState<LLMSettings | null>(null)
  const [showSettings, setShowSettings] = useState(false)
  const [savingModel, setSavingModel] = useState(false)

  // Taxonomy form
  const [taxFile, setTaxFile] = useState('')
  const [taxSample, setTaxSample] = useState(10000)
  const [taxStartBatch, setTaxStartBatch] = useState(1)
  const [taxCompressEvery, setTaxCompressEvery] = useState(10)
  const [taxRunning, setTaxRunning] = useState(false)

  // Annotation form
  const [annFile, setAnnFile] = useState('')
  const [annTaxonomy, setAnnTaxonomy] = useState('')
  const [annSample, setAnnSample] = useState(1000)
  const [annTemp, setAnnTemp] = useState(0.1)
  const [annWorkers, setAnnWorkers] = useState(4)
  const [annRunning, setAnnRunning] = useState(false)

  const refresh = useCallback(async () => {
    const [u, t, r] = await Promise.all([listUploads(), listTaxonomies(), listRuns()])
    setUploads(u.data)
    setTaxonomies(t.data)
    setRuns(r.data)
  }, [])

  useEffect(() => {
    refresh()
    getSettings().then(r => setLlmSettings(r.data)).catch(() => {})
  }, [refresh])

  const [uploadError, setUploadError] = useState<string | null>(null)

  const onDrop = useCallback(async (files: File[]) => {
    setUploadError(null)
    setUploading(true)
    try {
      for (const f of files) await uploadCSV(f)
      await refresh()
    } catch (err: any) {
      setUploadError(err?.response?.data?.detail ?? err?.message ?? 'Upload failed')
    } finally {
      setUploading(false)
    }
  }, [refresh])

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: { 'text/csv': ['.csv'] },
    multiple: true,
  })

  const handleRunTaxonomy = async () => {
    if (!taxFile) return
    setTaxRunning(true)
    try {
      await runTaxonomy({
        filename: taxFile,
        sample_size: taxSample,
        start_batch: taxStartBatch,
        compress_every: taxCompressEvery,
      })
      await refresh()
    } catch (err: any) {
      console.error('Taxonomy run failed', err)
    } finally {
      setTaxRunning(false)
    }
  }

  const handleRunAnnotation = async () => {
    if (!annFile || !annTaxonomy) return
    setAnnRunning(true)
    try {
      await runAnnotation({
        filename: annFile,
        taxonomy_path: annTaxonomy,
        sample_size: annSample,
        temperature: annTemp,
        workers: annWorkers,
      })
      await refresh()
    } catch (err: any) {
      console.error('Annotation run failed', err)
    } finally {
      setAnnRunning(false)
    }
  }

  const inputCls = 'w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500'
  const labelCls = 'block text-xs font-medium text-gray-600 mb-1'

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-start justify-between">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">Pipeline Hub</h2>
          <p className="text-sm text-gray-500 mt-1">
            Upload HR data, run taxonomy creation or annotation, and download results.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowSettings(v => !v)}
          className="flex items-center gap-1.5 px-3 py-2 text-sm text-gray-600 bg-white border border-gray-200 rounded-lg hover:bg-gray-50"
        >
          <Settings size={14} />
          {llmSettings ? llmSettings.openai_model : 'LLM Settings'}
        </button>
      </div>

      {/* LLM Settings Panel */}
      {showSettings && llmSettings && (
        <div className="bg-blue-50 border border-blue-200 rounded-xl p-4 flex items-center gap-6">
          <div className="flex-1">
            <p className="text-xs font-semibold text-blue-800 mb-1">LLM Model</p>
            <div className="flex gap-2 flex-wrap">
              {llmSettings.allowed_models.map(m => (
                <button
                  key={m}
                  type="button"
                  disabled={savingModel}
                  onClick={async () => {
                    setSavingModel(true)
                    try {
                      const res = await updateSettings({ openai_model: m })
                      setLlmSettings(res.data)
                    } finally {
                      setSavingModel(false)
                    }
                  }}
                  className={`px-3 py-1 rounded-full text-xs font-medium border transition-colors ${
                    llmSettings.openai_model === m
                      ? 'bg-blue-600 text-white border-blue-600'
                      : 'bg-white text-blue-700 border-blue-300 hover:bg-blue-100'
                  }`}
                >
                  {m}
                </button>
              ))}
            </div>
          </div>
          <div className="text-xs text-blue-700 space-y-0.5 text-right">
            <p><span className="font-semibold">gpt-4o-mini</span> — $0.15/$0.60 /M 🟢 cheapest</p>
            <p><span className="font-semibold">gpt-5-mini</span> — ~$1.10/$4.40 /M 🔵 better quality</p>
            <p><span className="font-semibold">gpt-5-nano</span> — ~$0.15/$0.60 /M ⚡ fastest</p>
          </div>
          {savingModel && <Loader2 size={16} className="animate-spin text-blue-500" />}
        </div>
      )}

      {/* Upload */}
      <div className="bg-white rounded-xl border border-gray-200 p-5 space-y-4">
        <h3 className="font-semibold text-gray-800 flex items-center gap-2">
          <Upload size={16} /> Upload CSV Files
        </h3>
        <div
          {...getRootProps()}
          className={`border-2 border-dashed rounded-lg p-8 text-center cursor-pointer transition-colors ${
            isDragActive ? 'border-brand-500 bg-brand-50' : 'border-gray-300 hover:border-brand-400'
          }`}
        >
          <input {...getInputProps()} />
          {uploading
            ? <Loader2 className="mx-auto text-brand-500 animate-spin" size={28} />
            : (
              <div>
                <Upload className="mx-auto text-gray-400 mb-2" size={28} />
                <p className="text-sm text-gray-600">
                  {isDragActive ? 'Drop files here…' : 'Drag & drop CSV files, or click to browse'}
                </p>
              </div>
            )
          }
        </div>
        {uploadError && (
          <p className="text-xs text-red-600 bg-red-50 border border-red-200 rounded px-3 py-2">
            {uploadError}
          </p>
        )}
        {uploads.length > 0 && (
          <div>
            <p className="text-xs font-medium text-gray-500 mb-2">Uploaded files</p>
            <div className="flex flex-wrap gap-2">
              {uploads.map(f => (
                <span key={f.filename} className="px-2 py-1 bg-gray-100 text-gray-700 rounded text-xs">
                  {f.filename} ({f.size_kb} KB)
                </span>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Pipeline form */}
      <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
        {/* Tabs */}
        <div className="flex border-b border-gray-200">
          {(['taxonomy', 'annotation'] as const).map(t => (
            <button
              type="button"
              key={t}
              onClick={() => setActiveTab(t)}
              className={`px-6 py-3 text-sm font-medium capitalize transition-colors ${
                activeTab === t
                  ? 'border-b-2 border-brand-600 text-brand-700'
                  : 'text-gray-500 hover:text-gray-700'
              }`}
            >
              {t === 'taxonomy' ? '1. Create Taxonomy' : '2. Annotate Awards'}
            </button>
          ))}
        </div>

        <div className="p-5">
          {activeTab === 'taxonomy' ? (
            <div className="space-y-4">
              <p className="text-xs text-gray-500">
                Iteratively builds a taxonomy from award messages using Claude (Stage 2).
              </p>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className={labelCls}>Input CSV file *</label>
                  <select className={inputCls} value={taxFile} onChange={e => setTaxFile(e.target.value)}>
                    <option value="">Select uploaded file…</option>
                    {uploads.map(f => <option key={f.filename} value={f.filename}>{f.filename}</option>)}
                  </select>
                </div>
                <div>
                  <label className={labelCls}>Sample size</label>
                  <input type="number" className={inputCls} value={taxSample}
                    onChange={e => setTaxSample(+e.target.value)} min={100} step={500} />
                </div>
                <div>
                  <label className={labelCls}>Start batch</label>
                  <input type="number" className={inputCls} value={taxStartBatch}
                    onChange={e => setTaxStartBatch(+e.target.value)} min={1} />
                </div>
                <div>
                  <label className={labelCls}>Compress every N batches</label>
                  <input type="number" className={inputCls} value={taxCompressEvery}
                    onChange={e => setTaxCompressEvery(+e.target.value)} min={1} />
                </div>
              </div>
              <button
                type="button"
                onClick={handleRunTaxonomy}
                disabled={!taxFile || taxRunning}
                className="flex items-center gap-2 px-5 py-2 bg-brand-600 text-white rounded-lg text-sm font-medium hover:bg-brand-700 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {taxRunning ? <Loader2 size={16} className="animate-spin" /> : <Play size={16} />}
                Run Taxonomy Creation
              </button>
            </div>
          ) : (
            <div className="space-y-4">
              <p className="text-xs text-gray-500">
                Classifies each award record using an existing taxonomy (Stage 3).
              </p>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className={labelCls}>Input CSV file *</label>
                  <select className={inputCls} value={annFile} onChange={e => setAnnFile(e.target.value)}>
                    <option value="">Select uploaded file…</option>
                    {uploads.map(f => <option key={f.filename} value={f.filename}>{f.filename}</option>)}
                  </select>
                </div>
                <div>
                  <label className={labelCls}>Taxonomy JSON *</label>
                  <select className={inputCls} value={annTaxonomy} onChange={e => setAnnTaxonomy(e.target.value)}>
                    <option value="">Select taxonomy file…</option>
                    {taxonomies.map(t => <option key={t.path} value={t.path}>{t.filename}</option>)}
                  </select>
                </div>
                <div>
                  <label className={labelCls}>Sample size (max 10,000)</label>
                  <input type="number" className={inputCls} value={annSample}
                    onChange={e => setAnnSample(+e.target.value)} min={100} max={10000} />
                </div>
                <div>
                  <label className={labelCls}>Temperature (0–1)</label>
                  <input type="number" className={inputCls} value={annTemp}
                    onChange={e => setAnnTemp(+e.target.value)} min={0} max={1} step={0.05} />
                </div>
                <div>
                  <label className={labelCls}>Concurrent workers (1–10)</label>
                  <input type="number" className={inputCls} value={annWorkers}
                    onChange={e => setAnnWorkers(+e.target.value)} min={1} max={10} />
                </div>
              </div>
              <button
                type="button"
                onClick={handleRunAnnotation}
                disabled={!annFile || !annTaxonomy || annRunning}
                className="flex items-center gap-2 px-5 py-2 bg-brand-600 text-white rounded-lg text-sm font-medium hover:bg-brand-700 disabled:opacity-50 disabled:cursor-not-allowed"
              >
                {annRunning ? <Loader2 size={16} className="animate-spin" /> : <Play size={16} />}
                Run Annotation
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Run history */}
      <div className="bg-white rounded-xl border border-gray-200 p-5">
        <div className="flex items-center justify-between mb-4">
          <h3 className="font-semibold text-gray-800">Run History</h3>
          <button type="button" onClick={refresh} className="flex items-center gap-1 text-xs text-gray-500 hover:text-gray-700">
            <RefreshCw size={12} /> Refresh
          </button>
        </div>
        {runs.length === 0 ? (
          <p className="text-sm text-gray-400 text-center py-6">No runs yet. Start a pipeline above.</p>
        ) : (
          <div className="space-y-2">
            {runs.map(r => <RunRow key={r.id} run={r} onRefresh={refresh} />)}
          </div>
        )}
      </div>
    </div>
  )
}
