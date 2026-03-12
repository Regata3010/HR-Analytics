import { ReactNode } from 'react'
import { NavLink } from 'react-router-dom'
import { LayoutDashboard, Workflow, BrainCircuit, Bot, Network, Scale, Trophy, Radar, TrendingUp, DollarSign, Bell, Plug, Download } from 'lucide-react'

const navItems = [
  { to: '/pipeline',    icon: Workflow,        label: 'Pipeline Hub' },
  { to: '/dashboard',   icon: LayoutDashboard, label: 'Analytics Dashboard' },
  { to: '/predictions', icon: BrainCircuit,    label: 'Predictions & Risk' },
  { to: '/copilot',     icon: Bot,             label: 'Manager Copilot' },
  { to: '/network',     icon: Network,         label: 'Recognition Network' },
  { to: '/fairness',    icon: Scale,           label: 'Fairness Audit' },
  { to: '/managers',    icon: Trophy,          label: 'Manager Effectiveness' },
  { to: '/drift',       icon: Radar,           label: 'Taxonomy Drift' },
  { to: '/outcomes',    icon: TrendingUp,      label: 'Outcome Correlation' },
  { to: '/roi',         icon: DollarSign,      label: 'ROI Calculator' },
  { to: '/pulse',        icon: Bell,            label: 'Pulse Bot' },
  { to: '/integrations', icon: Plug,            label: 'HRIS Connectors' },
  { to: '/export',       icon: Download,        label: 'Power BI Export' },
]

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <div className="flex h-screen">
      {/* Sidebar */}
      <aside className="w-56 bg-white border-r border-gray-200 flex flex-col">
        <div className="p-4 border-b border-gray-200">
          <h1 className="text-sm font-bold text-brand-700 leading-tight">
            HR Recognition<br />Intelligence Platform
          </h1>
        </div>
        <nav className="flex-1 p-3 space-y-1">
          {navItems.map(({ to, icon: Icon, label }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex items-center gap-2 px-3 py-2 rounded-lg text-sm transition-colors ${
                  isActive
                    ? 'bg-brand-50 text-brand-700 font-medium'
                    : 'text-gray-600 hover:bg-gray-100'
                }`
              }
            >
              <Icon size={16} />
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="p-3 border-t border-gray-200">
          <span className="text-xs text-gray-400">Phases 1–5 Active</span>
        </div>
      </aside>

      {/* Main */}
      <main className="flex-1 overflow-auto bg-gray-50">
        {children}
      </main>
    </div>
  )
}
