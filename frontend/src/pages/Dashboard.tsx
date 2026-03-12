import { useEffect, useState, useCallback } from 'react'
import {
  PieChart, Pie, Cell, Tooltip, Legend, ResponsiveContainer,
  Treemap, LineChart, Line, XAxis, YAxis, CartesianGrid,
  BarChart, Bar, AreaChart, Area, ScatterChart, Scatter,
} from 'recharts'
import {
  getFiles, getSummary, getCategories, getSubcategories,
  getSeasonality, getTrends, getDrift, getInequality, getDeptInequality,
} from '../api/analytics'

// ── colour palette ────────────────────────────────────────────────────────────
const COLORS = [
  '#E74C3C','#F39C12','#8E44AD','#27AE60','#2980B9',
  '#E67E22','#1ABC9C','#C0392B','#2ECC71','#9B59B6',
  '#3498DB','#F1C40F','#16A085','#D35400',
]
const color = (i: number) => COLORS[i % COLORS.length]

// ── shared card ───────────────────────────────────────────────────────────────
function Card({ title, children, className = '' }: { title?: string; children: React.ReactNode; className?: string }) {
  return (
    <div className={`bg-white rounded-xl border border-gray-200 p-5 ${className}`}>
      {title && <h3 className="font-semibold text-gray-700 mb-4 text-sm">{title}</h3>}
      {children}
    </div>
  )
}

function StatCard({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <Card>
      <p className="text-xs text-gray-500">{label}</p>
      <p className="text-2xl font-bold text-gray-900 mt-1">{value ?? '—'}</p>
      {sub && <p className="text-xs text-gray-400 mt-0.5">{sub}</p>}
    </Card>
  )
}

// ── file selector ─────────────────────────────────────────────────────────────
function FileSelector({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const [files, setFiles] = useState<{ filename: string; path: string }[]>([])
  useEffect(() => { getFiles().then(r => setFiles(r.data)) }, [])
  return (
    <select
      value={value}
      onChange={e => onChange(e.target.value)}
      className="border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
    >
      <option value="">Select annotated CSV…</option>
      {files.map(f => <option key={f.path} value={f.path}>{f.filename}</option>)}
    </select>
  )
}

// ── treemap custom content ────────────────────────────────────────────────────
const TreemapContent = ({ x, y, width, height, name, value, depth, index }: any) => {
  if (width < 30 || height < 20) return null
  return (
    <g>
      <rect x={x} y={y} width={width} height={height}
        fill={depth === 1 ? color(index) : `${color(index)}99`}
        stroke="#fff" strokeWidth={2} />
      {width > 60 && height > 30 && (
        <text x={x + width / 2} y={y + height / 2} textAnchor="middle"
          fill="#fff" fontSize={11} fontWeight={600}>
          {name?.length > 20 ? name.slice(0, 18) + '…' : name}
        </text>
      )}
      {width > 60 && height > 46 && (
        <text x={x + width / 2} y={y + height / 2 + 14} textAnchor="middle"
          fill="#ffffffcc" fontSize={10}>
          {value}
        </text>
      )}
    </g>
  )
}

// ══════════════════════════════════════════════════════════════════════════════
// TAB 1 — OVERVIEW
// ══════════════════════════════════════════════════════════════════════════════
function OverviewTab({ csvPath }: { csvPath: string }) {
  const [summary, setSummary] = useState<any>(null)
  const [categories, setCategories] = useState<any[]>([])
  const [subcategories, setSubcategories] = useState<any[]>([])
  const [selectedCat, setSelectedCat] = useState<string>('')

  useEffect(() => {
    if (!csvPath) return
    getSummary(csvPath).then(r => setSummary(r.data))
    getCategories(csvPath).then(r => { setCategories(r.data); setSelectedCat('') })
    getSubcategories(csvPath).then(r => setSubcategories(r.data))
  }, [csvPath])

  useEffect(() => {
    if (!csvPath || !selectedCat) {
      getSubcategories(csvPath).then(r => setSubcategories(r.data)).catch(() => {})
      return
    }
    getSubcategories(csvPath, selectedCat).then(r => setSubcategories(r.data))
  }, [selectedCat, csvPath])

  if (!csvPath) return <p className="text-gray-400 text-sm mt-8 text-center">Select a file above to view analytics.</p>

  // Build treemap data
  const treemapData = {
    name: 'root',
    children: (selectedCat ? categories.filter(c => c.category === selectedCat) : categories).map((cat, ci) => ({
      name: cat.category,
      children: subcategories
        .filter(s => s.category_name === cat.category)
        .map(s => ({ name: s.subcategory_name, value: s.count, colorIndex: ci })),
    })).filter(c => c.children.length > 0),
  }

  return (
    <div className="space-y-6">
      {/* Stats */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
        <StatCard label="Total Awards" value={(summary?.total_awards ?? '—').toLocaleString()} />
        <StatCard label="Recipients" value={(summary?.unique_recipients ?? '—').toLocaleString()} />
        <StatCard label="Nominators" value={(summary?.unique_nominators ?? '—').toLocaleString()} />
        <StatCard label="Categories" value={summary?.num_categories ?? '—'} />
        <StatCard label="Subcategories" value={summary?.num_subcategories ?? '—'} />
        <StatCard label="Avg / Person" value={summary?.avg_per_recipient ?? '—'}
          sub={summary?.date_range ? `${summary.date_range.min} → ${summary.date_range.max}` : ''} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Donut */}
        <Card title="Category Distribution">
          <ResponsiveContainer width="100%" height={300}>
            <PieChart>
              <Pie data={categories} dataKey="count" nameKey="category"
                innerRadius={70} outerRadius={120}
                label={(props) => {
                  const { category, pct } = props as any
                  return `${pct}%`
                }} labelLine={false}>
                {categories.map((_, i) => <Cell key={i} fill={color(i)} />)}
              </Pie>
              <Tooltip formatter={(v: any, n: any) => [v, n]} />
              <Legend formatter={(v) => v.length > 25 ? v.slice(0, 23) + '…' : v} />
            </PieChart>
          </ResponsiveContainer>
        </Card>

        {/* Bar */}
        <Card title="Category Counts">
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={categories} layout="vertical" margin={{ left: 20 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis type="number" />
              <YAxis type="category" dataKey="category" width={150}
                tick={{ fontSize: 11 }} tickFormatter={v => v.length > 22 ? v.slice(0, 20) + '…' : v} />
              <Tooltip />
              <Bar dataKey="count" radius={[0, 4, 4, 0]}>
                {categories.map((_, i) => <Cell key={i} fill={color(i)} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </Card>
      </div>

      {/* Treemap */}
      <Card title="Subcategory Treemap">
        <div className="flex items-center gap-3 mb-4">
          <span className="text-xs text-gray-500">Filter by category:</span>
          <select className="border border-gray-300 rounded px-2 py-1 text-xs"
            value={selectedCat} onChange={e => setSelectedCat(e.target.value)}>
            <option value="">All categories</option>
            {categories.map(c => <option key={c.category} value={c.category}>{c.category}</option>)}
          </select>
        </div>
        <ResponsiveContainer width="100%" height={380}>
          <Treemap data={treemapData.children} dataKey="value"
            content={<TreemapContent />} />
        </ResponsiveContainer>
      </Card>
    </div>
  )
}

// ══════════════════════════════════════════════════════════════════════════════
// TAB 2 — SEASONALITY
// ══════════════════════════════════════════════════════════════════════════════
function SeasonalityTab({ csvPath }: { csvPath: string }) {
  const [granularity, setGranularity] = useState<'day' | 'week' | 'month'>('month')
  const [seasonality, setSeasonality] = useState<any[]>([])
  const [trends, setTrends] = useState<any[]>([])
  const [categories, setCategories] = useState<string[]>([])

  useEffect(() => {
    if (!csvPath) return
    getSeasonality(csvPath, granularity).then(r => setSeasonality(r.data))
    getTrends(csvPath).then(r => {
      setTrends(r.data)
      if (r.data.length > 0) {
        setCategories(Object.keys(r.data[0]).filter(k => k !== 'month'))
      }
    })
  }, [csvPath, granularity])

  if (!csvPath) return <p className="text-gray-400 text-sm mt-8 text-center">Select a file above.</p>

  return (
    <div className="space-y-6">
      {/* Volume over time */}
      <Card title="Recognition Volume Over Time">
        <div className="flex gap-2 mb-4">
          {(['day', 'week', 'month'] as const).map(g => (
            <button key={g} onClick={() => setGranularity(g)}
              className={`px-3 py-1 rounded text-xs font-medium capitalize ${
                granularity === g ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
              }`}>
              {g}
            </button>
          ))}
        </div>
        <ResponsiveContainer width="100%" height={280}>
          <AreaChart data={seasonality}>
            <defs>
              <linearGradient id="volumeGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.3} />
                <stop offset="95%" stopColor="#3b82f6" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="date" tick={{ fontSize: 10 }}
              tickFormatter={v => v.slice(0, 7)} interval="preserveStartEnd" />
            <YAxis />
            <Tooltip />
            <Area type="monotone" dataKey="count" stroke="#3b82f6"
              fill="url(#volumeGrad)" strokeWidth={2} />
          </AreaChart>
        </ResponsiveContainer>
      </Card>

      {/* Category trends */}
      <Card title="Category Trends by Month">
        <ResponsiveContainer width="100%" height={320}>
          <LineChart data={trends}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="month" tick={{ fontSize: 10 }}
              tickFormatter={v => v.slice(0, 7)} interval="preserveStartEnd" />
            <YAxis />
            <Tooltip />
            <Legend formatter={v => v.length > 25 ? v.slice(0, 23) + '…' : v} />
            {categories.map((cat, i) => (
              <Line key={cat} type="monotone" dataKey={cat} stroke={color(i)}
                dot={false} strokeWidth={2} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </Card>
    </div>
  )
}

// ══════════════════════════════════════════════════════════════════════════════
// TAB 3 — TAXONOMY DRIFT
// ══════════════════════════════════════════════════════════════════════════════
function DriftTab({ csvPath }: { csvPath: string }) {
  const [drift, setDrift] = useState<any[]>([])
  const [categories, setCategories] = useState<string[]>([])

  useEffect(() => {
    if (!csvPath) return
    getDrift(csvPath).then(r => {
      setDrift(r.data)
      if (r.data.length > 0) {
        setCategories(Object.keys(r.data[0]).filter(k => k !== 'year'))
      }
    })
  }, [csvPath])

  if (!csvPath) return <p className="text-gray-400 text-sm mt-8 text-center">Select a file above.</p>

  // Compute fastest growing / declining
  const changes: { category: string; change: number }[] = []
  if (drift.length >= 2) {
    const first = drift[0], last = drift[drift.length - 1]
    categories.forEach(cat => {
      changes.push({ category: cat, change: +(((last[cat] ?? 0) - (first[cat] ?? 0)).toFixed(2)) })
    })
    changes.sort((a, b) => Math.abs(b.change) - Math.abs(a.change))
  }

  return (
    <div className="space-y-6">
      <Card title="Category Share (%) by Year — Taxonomy Drift">
        <ResponsiveContainer width="100%" height={360}>
          <AreaChart data={drift} stackOffset="expand">
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="year" />
            <YAxis tickFormatter={v => `${(v * 100).toFixed(0)}%`} />
            <Tooltip formatter={(v: any) => `${(+v * 100).toFixed(1)}%`} />
            <Legend formatter={v => v.length > 22 ? v.slice(0, 20) + '…' : v} />
            {categories.map((cat, i) => (
              <Area key={cat} type="monotone" dataKey={cat} stackId="1"
                stroke={color(i)} fill={color(i)} strokeWidth={1} />
            ))}
          </AreaChart>
        </ResponsiveContainer>
      </Card>

      {changes.length > 0 && (
        <Card title="Biggest Movers (first year → last year)">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {changes.slice(0, 8).map(({ category, change }) => (
              <div key={category} className="flex items-center justify-between p-3 rounded-lg bg-gray-50">
                <span className="text-sm text-gray-700 truncate max-w-[70%]">{category}</span>
                <span className={`text-sm font-bold ${change > 0 ? 'text-green-600' : 'text-red-500'}`}>
                  {change > 0 ? '+' : ''}{change}pp
                </span>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  )
}

// ══════════════════════════════════════════════════════════════════════════════
// TAB 4 — INEQUALITY INDEX
// ══════════════════════════════════════════════════════════════════════════════
function InequalityTab({ csvPath }: { csvPath: string }) {
  const [groupBy, setGroupBy] = useState('recipient')
  const [inequality, setInequality] = useState<any>(null)
  const [deptData, setDeptData] = useState<any[]>([])

  useEffect(() => {
    if (!csvPath) return
    getInequality(csvPath, groupBy).then(r => setInequality(r.data))
    getDeptInequality(csvPath).then(r => setDeptData(r.data)).catch(() => {})
  }, [csvPath, groupBy])

  if (!csvPath) return <p className="text-gray-400 text-sm mt-8 text-center">Select a file above.</p>

  const giniColor = (g: number) =>
    g < 0.3 ? 'text-green-600' : g < 0.6 ? 'text-amber-500' : 'text-red-600'

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Gini + top 10 */}
        <Card title="Recognition Concentration">
          <div className="flex gap-2 mb-5">
            {['recipient', 'nominator', 'department', 'business_unit'].map(g => (
              <button key={g} onClick={() => setGroupBy(g)}
                className={`px-3 py-1 rounded text-xs font-medium capitalize ${
                  groupBy === g ? 'bg-blue-600 text-white' : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                }`}>
                {g.replace('_', ' ')}
              </button>
            ))}
          </div>

          {inequality && (
            <>
              <div className="flex items-center gap-4 mb-5 p-4 rounded-lg bg-gray-50">
                <div>
                  <p className="text-xs text-gray-500">Gini Coefficient</p>
                  <p className={`text-4xl font-bold ${giniColor(inequality.gini)}`}>
                    {inequality.gini.toFixed(3)}
                  </p>
                  <p className="text-xs text-gray-400 mt-1">
                    {inequality.gini < 0.3 ? '🟢 Fairly equal' : inequality.gini < 0.6 ? '🟡 Moderately concentrated' : '🔴 Highly concentrated'}
                  </p>
                </div>
                <div className="text-xs text-gray-500">
                  <p>{inequality.total_entities.toLocaleString()} unique {groupBy.replace('_', ' ')}s</p>
                </div>
              </div>

              <p className="text-xs font-medium text-gray-500 mb-2">Top 10</p>
              <ResponsiveContainer width="100%" height={220}>
                <BarChart data={inequality.top10} layout="vertical" margin={{ left: 10 }}>
                  <XAxis type="number" />
                  <YAxis type="category" dataKey="name" width={140}
                    tick={{ fontSize: 10 }} tickFormatter={v => v?.length > 20 ? v.slice(0, 18) + '…' : v} />
                  <Tooltip />
                  <Bar dataKey="count" radius={[0, 4, 4, 0]}>
                    {(inequality.top10 ?? []).map((_: any, i: number) => <Cell key={i} fill={color(i)} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </>
          )}
        </Card>

        {/* Lorenz curve */}
        <Card title="Lorenz Curve">
          {inequality && (
            <ResponsiveContainer width="100%" height={320}>
              <ScatterChart margin={{ top: 10, right: 20, bottom: 10, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="x" type="number" domain={[0, 1]} name="Cumulative Population %"
                  tickFormatter={v => `${(v * 100).toFixed(0)}%`} />
                <YAxis dataKey="y" type="number" domain={[0, 1]} name="Cumulative Awards %"
                  tickFormatter={v => `${(v * 100).toFixed(0)}%`} />
                <Tooltip formatter={(v: any) => `${(+v * 100).toFixed(1)}%`} />
                {/* Equality line */}
                <Scatter data={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} line={{ stroke: '#94a3b8', strokeDasharray: '6 3' }}
                  fill="none" legendType="none" name="Perfect equality" />
                <Scatter data={inequality.lorenz} line={{ stroke: '#3b82f6', strokeWidth: 2 }}
                  fill="#3b82f6" name="Lorenz curve" />
              </ScatterChart>
            </ResponsiveContainer>
          )}
          <p className="text-xs text-gray-400 mt-2 text-center">
            Further from diagonal = more concentrated recognition
          </p>
        </Card>
      </div>

      {/* Per-department Gini */}
      {deptData.length > 0 && (
        <Card title="Gini Coefficient by Department">
          <ResponsiveContainer width="100%" height={Math.max(250, deptData.length * 28)}>
            <BarChart data={deptData.slice(0, 20)} layout="vertical" margin={{ left: 20 }}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis type="number" domain={[0, 1]} />
              <YAxis type="category" dataKey="department" width={180}
                tick={{ fontSize: 10 }} tickFormatter={v => v?.length > 26 ? v.slice(0, 24) + '…' : v} />
              <Tooltip formatter={(v: any) => v.toFixed(3)} />
              <Bar dataKey="gini" radius={[0, 4, 4, 0]}>
                {deptData.slice(0, 20).map((_: any, i: number) => (
                  <Cell key={i} fill={deptData[i].gini < 0.3 ? '#22c55e' : deptData[i].gini < 0.6 ? '#f59e0b' : '#ef4444'} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </Card>
      )}
    </div>
  )
}

// ══════════════════════════════════════════════════════════════════════════════
// MAIN DASHBOARD PAGE
// ══════════════════════════════════════════════════════════════════════════════
const TABS = [
  { id: 'overview', label: '📊 Overview' },
  { id: 'seasonality', label: '📅 Seasonality' },
  { id: 'drift', label: '🔀 Taxonomy Drift' },
  { id: 'inequality', label: '⚖️ Inequality' },
] as const

type TabId = typeof TABS[number]['id']

export default function Dashboard() {
  const [csvPath, setCsvPath] = useState('')
  const [activeTab, setActiveTab] = useState<TabId>('overview')

  return (
    <div className="p-6 max-w-7xl mx-auto space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div>
          <h2 className="text-2xl font-bold text-gray-900">Analytics Dashboard</h2>
          <p className="text-sm text-gray-500 mt-1">Explore recognition patterns, trends and equity.</p>
        </div>
        <FileSelector value={csvPath} onChange={setCsvPath} />
      </div>

      {/* Tabs */}
      <div className="flex border-b border-gray-200 gap-1">
        {TABS.map(t => (
          <button key={t.id} onClick={() => setActiveTab(t.id)}
            className={`px-5 py-2.5 text-sm font-medium transition-colors ${
              activeTab === t.id
                ? 'border-b-2 border-blue-600 text-blue-700'
                : 'text-gray-500 hover:text-gray-700'
            }`}>
            {t.label}
          </button>
        ))}
      </div>

      {/* Tab content */}
      {activeTab === 'overview'     && <OverviewTab csvPath={csvPath} />}
      {activeTab === 'seasonality'  && <SeasonalityTab csvPath={csvPath} />}
      {activeTab === 'drift'        && <DriftTab csvPath={csvPath} />}
      {activeTab === 'inequality'   && <InequalityTab csvPath={csvPath} />}
    </div>
  )
}
