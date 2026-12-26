import {
  Activity,
  Database,
  FileSearch,
  LayoutDashboard,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
} from 'lucide-react'
import { cn } from '../../lib/format'

export type NavTab = 'dashboard' | 'disputes' | 'fraud-intel' | 'audit' | 'sources'

interface AppShellProps {
  activeTab: NavTab
  onNavigate: (tab: NavTab) => void
  onResetDemo: () => void
  resetting: boolean
  pendingCount: number
  sourceCount: number
  children: React.ReactNode
}

const navItems: { id: NavTab; label: string; icon: typeof LayoutDashboard; description: string }[] = [
  { id: 'dashboard', label: 'Command Center', icon: LayoutDashboard, description: 'KPIs & risk overview' },
  { id: 'disputes', label: 'Dispute Queue', icon: FileSearch, description: 'Investigate & approve' },
  { id: 'fraud-intel', label: 'Fraud Intelligence', icon: ShieldAlert, description: 'Cross-dispute & patterns' },
  { id: 'audit', label: 'Audit Trail', icon: Activity, description: 'Revisions & approvals' },
  { id: 'sources', label: 'Data Sources', icon: Database, description: 'Mock JSON feeds' },
]

export function AppShell({
  activeTab,
  onNavigate,
  onResetDemo,
  resetting,
  pendingCount,
  sourceCount,
  children,
}: AppShellProps) {
  return (
    <div className="flex h-screen overflow-hidden bg-slate-50">
      {/* Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col bg-slate-950 text-slate-200 lg:flex">
        {/* Brand */}
        <div className="flex items-center gap-3 border-b border-slate-800/80 px-5 py-5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-emerald-500 shadow-lg shadow-indigo-500/20">
            <ShieldCheck className="h-5 w-5 text-white" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-1.5">
              <span className="truncate text-sm font-bold tracking-tight text-white">
                ProofPilot AI
              </span>
            </div>
            <p className="truncate text-[11px] text-slate-400">
              Every Claim Deserves Proof.
            </p>
          </div>
        </div>

        {/* Navigation */}
        <nav className="flex-1 space-y-1 px-3 py-4">
          <p className="px-3 pb-2 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
            Trust & Safety Ops
          </p>
          {navItems.map((item) => {
            const Icon = item.icon
            const active = activeTab === item.id
            return (
              <button
                key={item.id}
                onClick={() => onNavigate(item.id)}
                className={cn(
                  'group flex w-full items-center justify-between rounded-lg px-3 py-2.5 text-left transition-all',
                  active
                    ? 'bg-indigo-600/20 text-white ring-1 ring-indigo-500/40'
                    : 'text-slate-400 hover:bg-slate-900 hover:text-slate-100',
                )}
              >
                <div className="flex items-center gap-3">
                  <Icon
                    className={cn(
                      'h-4 w-4 transition-colors',
                      active ? 'text-indigo-400' : 'text-slate-500 group-hover:text-slate-300',
                    )}
                  />
                  <div>
                    <div className="text-sm font-medium leading-tight">{item.label}</div>
                    <div className="text-[11px] text-slate-500">{item.description}</div>
                  </div>
                </div>
                {item.id === 'disputes' && pendingCount > 0 && (
                  <span className="rounded-full bg-indigo-500 px-2 py-0.5 font-mono text-[10px] font-bold text-white">
                    {pendingCount}
                  </span>
                )}
              </button>
            )
          })}
        </nav>

        {/* Bottom Status Card */}
        <div className="space-y-3 border-t border-slate-800/80 p-4">
          <div className="rounded-lg border border-slate-800 bg-slate-900/70 p-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5 text-xs font-medium text-slate-200">
                <Sparkles className="h-3.5 w-3.5 text-emerald-400" />
                Reasoning Engine
              </div>
              <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-emerald-300">
                LOCAL + VERTEX
              </span>
            </div>
            <p className="mt-1.5 text-[11px] leading-relaxed text-slate-400">
              Deterministic proof engine active by default. Vertex AI Gemini (ADC) integrated with strict citation guardrails.
            </p>
          </div>

          <button
            onClick={onResetDemo}
            disabled={resetting}
            className="flex w-full items-center justify-center gap-2 rounded-lg border border-slate-700/80 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-300 transition hover:border-slate-600 hover:bg-slate-800 hover:text-white disabled:opacity-50"
          >
            <RotateCcw className={cn('h-3.5 w-3.5', resetting && 'animate-spin')} />
            {resetting ? 'Resetting demo…' : 'Reset Demo Data'}
          </button>
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        {/* Top bar (mobile nav + status strip) */}
        <header className="flex h-14 shrink-0 items-center justify-between border-b border-slate-200 bg-white px-4 lg:px-7">
          <div className="flex items-center gap-3">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-950 text-white lg:hidden">
              <ShieldCheck className="h-4 w-4 text-emerald-400" />
            </div>
            <div className="hidden items-center gap-2 sm:flex">
              <span className="inline-flex h-2 w-2 rounded-full bg-emerald-500" />
              <span className="text-xs font-medium text-slate-600">
                {sourceCount} Independent Data Sources Connected
              </span>
              <span className="text-slate-300">•</span>
              <span className="text-xs text-slate-500">Human-in-the-Loop Gate Enforced</span>
            </div>
            {/* Compact mobile nav */}
            <div className="flex items-center gap-1 lg:hidden">
              {navItems.map((item) => (
                <button
                  key={item.id}
                  onClick={() => onNavigate(item.id)}
                  className={cn(
                    'rounded-md px-2 py-1 text-xs font-medium',
                    activeTab === item.id
                      ? 'bg-slate-900 text-white'
                      : 'text-slate-600 hover:bg-slate-100',
                  )}
                >
                  {item.label.split(' ')[0]}
                </button>
              ))}
            </div>
          </div>

          <div className="flex items-center gap-3">
            <span className="hidden rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-medium text-slate-600 sm:inline-flex">
              Zero Cloud Billing • Local Mode
            </span>
            <div className="flex items-center gap-2 rounded-full border border-slate-200 bg-slate-50 py-1 pl-1 pr-3">
              <div className="flex h-6 w-6 items-center justify-center rounded-full bg-indigo-600 text-[10px] font-bold text-white">
                AR
              </div>
              <span className="text-xs font-medium text-slate-700">Alex Rivera</span>
            </div>
          </div>
        </header>

        {/* Scrollable page body */}
        <main className="scrollbar-thin flex-1 overflow-y-auto px-4 py-6 lg:px-7">
          <div className="mx-auto max-w-[1440px]">{children}</div>
        </main>
      </div>
    </div>
  )
}
