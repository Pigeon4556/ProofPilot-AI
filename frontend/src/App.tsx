import { useCallback, useEffect, useState } from 'react'
import { RefreshCw, ShieldAlert } from 'lucide-react'
import { api } from './api/client'
import type {
  AuditLogEntry,
  DashboardSummaryResponse,
  DisputeRecord,
  SourcesResponse,
} from './types'
import { AppShell, type NavTab } from './components/layout/AppShell'
import { DashboardPage } from './pages/DashboardPage'
import { DisputesPage } from './pages/DisputesPage'
import { CaseDetailPage } from './pages/CaseDetailPage'
import { AuditLogPage } from './pages/AuditLogPage'
import { SourcesPage } from './pages/SourcesPage'
import { FraudIntelligencePage } from './pages/FraudIntelligencePage'

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>('dashboard')
  const [selectedDisputeId, setSelectedDisputeId] = useState<string | null>(null)
  const [dashboard, setDashboard] = useState<DashboardSummaryResponse | null>(null)
  const [disputes, setDisputes] = useState<DisputeRecord[]>([])
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([])
  const [sources, setSources] = useState<SourcesResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [resetting, setResetting] = useState(false)
  const [error, setError] = useState('')

  const refreshAll = useCallback(async () => {
    try {
      setError('')
      const [dash, list, logs, srcs] = await Promise.all([
        api.getDashboard(),
        api.getDisputes(),
        api.getAuditLogs(),
        api.getSources(),
      ])
      setDashboard(dash)
      setDisputes(list)
      setAuditLogs(logs)
      setSources(srcs)
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Unable to reach ProofPilot AI backend on http://127.0.0.1:8000',
      )
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void refreshAll()
  }, [refreshAll])

  const handleNavigate = (tab: NavTab) => {
    setSelectedDisputeId(null)
    setActiveTab(tab)
  }

  const handleSelectDispute = (id: string) => {
    setSelectedDisputeId(id)
    setActiveTab('disputes')
  }

  const handleResetDemo = async () => {
    setResetting(true)
    try {
      await api.resetDemo()
      setSelectedDisputeId(null)
      await refreshAll()
      setActiveTab('dashboard')
    } finally {
      setResetting(false)
    }
  }

  return (
    <AppShell
      activeTab={activeTab}
      onNavigate={handleNavigate}
      onResetDemo={handleResetDemo}
      resetting={resetting}
      pendingCount={dashboard?.kpis.pending_approval ?? 0}
      sourceCount={dashboard?.kpis.independent_sources ?? 6}
    >
      {loading && !dashboard ? (
        <div className="flex h-[60vh] items-center justify-center">
          <div className="flex items-center gap-2.5 text-sm font-medium text-slate-600">
            <RefreshCw className="h-4 w-4 animate-spin text-indigo-600" />
            Connecting to ProofPilot AI investigation engine…
          </div>
        </div>
      ) : error && !dashboard ? (
        <div className="mx-auto mt-16 max-w-lg rounded-2xl border border-rose-200 bg-white p-8 text-center shadow-card">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-xl bg-rose-50 text-rose-600">
            <ShieldAlert className="h-6 w-6" />
          </div>
          <h2 className="mt-4 text-base font-semibold text-slate-900">
            Backend API Not Reachable
          </h2>
          <p className="mt-1.5 text-xs text-slate-600">{error}</p>
          <button
            onClick={() => {
              setLoading(true)
              void refreshAll()
            }}
            className="mt-5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
          >
            Retry Connection
          </button>
        </div>
      ) : selectedDisputeId ? (
        <CaseDetailPage
          disputeId={selectedDisputeId}
          onBack={() => setSelectedDisputeId(null)}
          onDataChanged={() => void refreshAll()}
        />
      ) : activeTab === 'dashboard' && dashboard ? (
        <DashboardPage
          data={dashboard}
          onSelectDispute={handleSelectDispute}
          onOpenQueue={() => handleNavigate('disputes')}
        />
      ) : activeTab === 'disputes' ? (
        <DisputesPage disputes={disputes} onSelectDispute={handleSelectDispute} />
      ) : activeTab === 'fraud-intel' ? (
        <FraudIntelligencePage onSelectDispute={handleSelectDispute} />
      ) : activeTab === 'audit' ? (
        <AuditLogPage logs={auditLogs} onSelectDispute={handleSelectDispute} />
      ) : activeTab === 'sources' && sources ? (
        <SourcesPage data={sources} />
      ) : null}
    </AppShell>
  )
}

export default App
