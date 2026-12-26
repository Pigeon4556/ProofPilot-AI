import { useEffect, useState, useMemo } from 'react'
import {
  AlertTriangle,
  Layers,
  Network,
  RefreshCw,
  Search,
  Shield,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react'
import { api } from '../api/client'
import type {
  FraudIntelligenceOverviewResponse,
  FraudSignal,
  FraudSignalType,
  Severity,
  SignalReviewStatus,
} from '../types'
import {
  cn,
  formatDateTime,
} from '../lib/format'
import {
  Card,
  SeverityBadge,
} from '../components/ui/Primitives'

interface FraudIntelligencePageProps {
  onSelectDispute: (id: string) => void
}

const SIGNAL_TYPE_LABELS: Record<FraudSignalType, string> = {
  REPEAT_CLAIM_PATTERN: 'Repeat Claim & Dispute Velocity',
  PROMO_ABUSE_PATTERN: 'Promo Abuse & Stacking Pattern',
  DUPLICATE_TRANSACTION: 'Duplicate Transaction / Auth Hold',
  SHARED_DELIVERY_ADDRESS: 'Shared Delivery Address / Account Link',
  REPEATED_RECEIPT_TAMPERING: 'Receipt Discrepancy & Tampering',
  DELIVERY_EVIDENCE_ANOMALY: 'Carrier Delivery Evidence Anomaly',
  CROSS_ACCOUNT_PATTERN: 'Cross-Account Device / IP Cluster',
}

const STATUS_TONES: Record<SignalReviewStatus, { bg: string; text: string; border: string }> = {
  PENDING_REVIEW: { bg: 'bg-rose-50', text: 'text-rose-700', border: 'border-rose-200' },
  INVESTIGATING: { bg: 'bg-amber-50', text: 'text-amber-700', border: 'border-amber-200' },
  CONFIRMED_LEAD: { bg: 'bg-indigo-50', text: 'text-indigo-700', border: 'border-indigo-200' },
  DISMISSED_FALSE_POSITIVE: { bg: 'bg-slate-100', text: 'text-slate-600', border: 'border-slate-200' },
}

export function FraudIntelligencePage({ onSelectDispute }: FraudIntelligencePageProps) {
  const [data, setData] = useState<FraudIntelligenceOverviewResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [selectedType, setSelectedType] = useState<FraudSignalType | ''>('')
  const [selectedSeverity, setSelectedSeverity] = useState<Severity | ''>('')
  const [selectedStatus, setSelectedStatus] = useState<SignalReviewStatus | ''>('')
  const [selectedSignal, setSelectedSignal] = useState<FraudSignal | null>(null)
  const [statusUpdating, setStatusUpdating] = useState<string | null>(null)

  const loadData = async () => {
    try {
      setLoading(true)
      setError('')
      const res = await api.getFraudOverview()
      setData(res)
      if (res.signals.length > 0 && !selectedSignal) {
        setSelectedSignal(res.signals[0])
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load fraud intelligence overview')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadData()
  }, [])

  const handleUpdateStatus = async (signalId: string, newStatus: SignalReviewStatus) => {
    try {
      setStatusUpdating(signalId)
      const updated = await api.updateSignalStatus(signalId, { review_status: newStatus })
      setData((prev) => {
        if (!prev) return prev
        const updatedSignals = prev.signals.map((s) => (s.signal_id === signalId ? updated : s))
        return {
          ...prev,
          signals: updatedSignals,
          review_status_breakdown: {
            ...prev.review_status_breakdown,
            [newStatus]: (prev.review_status_breakdown[newStatus] ?? 0) + 1,
          },
        }
      })
      if (selectedSignal?.signal_id === signalId) {
        setSelectedSignal(updated)
      }
    } catch (err) {
      console.error('Failed to update signal review status', err)
    } finally {
      setStatusUpdating(null)
    }
  }

  const filteredSignals = useMemo(() => {
    if (!data) return []
    return data.signals.filter((s) => {
      if (selectedType && s.signal_type !== selectedType) return false
      if (selectedSeverity && s.severity !== selectedSeverity) return false
      if (selectedStatus && s.review_status !== selectedStatus) return false
      if (search) {
        const query = search.toLowerCase()
        const matchId = s.signal_id.toLowerCase().includes(query)
        const matchTitle = s.title.toLowerCase().includes(query)
        const matchDesc = s.description.toLowerCase().includes(query)
        const matchDispute = s.affected_dispute_ids.some((d) => d.toLowerCase().includes(query))
        const matchCustomer = s.affected_customer_ids.some((c) => c.toLowerCase().includes(query))
        if (!matchId && !matchTitle && !matchDesc && !matchDispute && !matchCustomer) return false
      }
      return true
    })
  }, [data, selectedType, selectedSeverity, selectedStatus, search])

  if (loading && !data) {
    return (
      <div className="flex h-96 items-center justify-center">
        <div className="flex items-center gap-2.5 text-sm font-medium text-slate-600">
          <RefreshCw className="h-4 w-4 animate-spin text-indigo-600" />
          Analyzing cross-dispute relationships and fraud patterns…
        </div>
      </div>
    )
  }

  if (error && !data) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-center text-rose-800">
        <AlertTriangle className="mx-auto h-8 w-8 text-rose-600" />
        <h3 className="mt-2 text-base font-semibold">Fraud Intelligence Error</h3>
        <p className="mt-1 text-xs text-rose-700">{error}</p>
        <button
          onClick={() => void loadData()}
          className="mt-4 rounded-lg bg-rose-700 px-4 py-2 text-xs font-semibold text-white hover:bg-rose-800"
        >
          Retry Analysis
        </button>
      </div>
    )
  }

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <div className="flex items-center gap-2">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-rose-100 text-rose-700">
              <Network className="h-4 w-4" />
            </span>
            <h1 className="text-xl font-bold tracking-tight text-slate-900">
              Cross-Dispute Fraud Intelligence
            </h1>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Explainable multi-entity graph linking repeat dispute velocity, device clusters, receipt tampering, and promo syndicates.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => void loadData()}
            disabled={loading}
            className="flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 shadow-sm transition hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw className={cn('h-3.5 w-3.5', loading && 'animate-spin')} />
            Refresh Intelligence
          </button>
        </div>
      </div>

      {/* Ethical Safeguard Banner */}
      <div className="rounded-xl border border-indigo-100 bg-gradient-to-r from-indigo-50/80 via-white to-indigo-50/40 p-4">
        <div className="flex items-start gap-3">
          <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-indigo-600" />
          <div className="text-xs leading-relaxed text-slate-700">
            <span className="font-semibold text-indigo-900">Responsible AI Safeguard: </span>
            Cross-dispute signals and shared network identifiers serve as investigative leads for human analysts.
            In accordance with ProofPilot AI principles, shared attributes alone <strong>never</strong> trigger automated claim rejection or establish culpability without direct, verified proof.
          </div>
        </div>
      </div>

      {/* KPI Cards */}
      {data && (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <Card className="p-4">
            <div className="flex items-center justify-between text-slate-500">
              <span className="text-xs font-medium uppercase tracking-wider">Signals Detected</span>
              <Layers className="h-4 w-4 text-indigo-600" />
            </div>
            <div className="mt-2 text-2xl font-bold text-slate-900">{data.total_signals_detected}</div>
            <p className="mt-1 text-[11px] text-slate-500">
              Across {data.total_disputes_analyzed} analyzed dispute cases
            </p>
          </Card>

          <Card className="p-4">
            <div className="flex items-center justify-between text-slate-500">
              <span className="text-xs font-medium uppercase tracking-wider">High / Critical Priority</span>
              <ShieldAlert className="h-4 w-4 text-rose-600" />
            </div>
            <div className="mt-2 text-2xl font-bold text-rose-600">
              {data.high_priority_signals_count}
            </div>
            <p className="mt-1 text-[11px] text-slate-500">
              {data.severity_breakdown.CRITICAL ?? 0} Critical • {data.severity_breakdown.HIGH ?? 0} High priority
            </p>
          </Card>

          <Card className="p-4">
            <div className="flex items-center justify-between text-slate-500">
              <span className="text-xs font-medium uppercase tracking-wider">Affected Disputes</span>
              <Network className="h-4 w-4 text-emerald-600" />
            </div>
            <div className="mt-2 text-2xl font-bold text-emerald-700">{data.affected_disputes_count}</div>
            <p className="mt-1 text-[11px] text-slate-500">
              Cases connected in intelligence graph
            </p>
          </Card>

          <Card className="p-4">
            <div className="flex items-center justify-between text-slate-500">
              <span className="text-xs font-medium uppercase tracking-wider">Pending Review</span>
              <Shield className="h-4 w-4 text-amber-600" />
            </div>
            <div className="mt-2 text-2xl font-bold text-amber-700">
              {data.review_status_breakdown.PENDING_REVIEW ?? 0}
            </div>
            <p className="mt-1 text-[11px] text-slate-500">
              {data.review_status_breakdown.INVESTIGATING ?? 0} Currently investigating
            </p>
          </Card>
        </div>
      )}

      {/* Filters and Signal Explorer */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left Column: Filterable Signal Table (7 cols) */}
        <div className="space-y-4 lg:col-span-7">
          <Card className="p-4">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="relative flex-1">
                <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-400" />
                <input
                  type="text"
                  placeholder="Search by signal, dispute ID, or customer…"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  className="w-full rounded-lg border border-slate-200 py-1.5 pl-8 pr-3 text-xs focus:border-indigo-500 focus:outline-none"
                />
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <select
                  value={selectedType}
                  onChange={(e) => setSelectedType(e.target.value as FraudSignalType | '')}
                  className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-700 focus:border-indigo-500 focus:outline-none"
                >
                  <option value="">All Signal Types</option>
                  <option value="REPEAT_CLAIM_PATTERN">Repeat Claim Velocity</option>
                  <option value="CROSS_ACCOUNT_PATTERN">Device / IP Cluster</option>
                  <option value="REPEATED_RECEIPT_TAMPERING">Receipt Tampering</option>
                  <option value="PROMO_ABUSE_PATTERN">Promo Abuse</option>
                  <option value="DUPLICATE_TRANSACTION">Duplicate Auth</option>
                  <option value="SHARED_DELIVERY_ADDRESS">Shared Address</option>
                </select>

                <select
                  value={selectedSeverity}
                  onChange={(e) => setSelectedSeverity(e.target.value as Severity | '')}
                  className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-700 focus:border-indigo-500 focus:outline-none"
                >
                  <option value="">All Severities</option>
                  <option value="CRITICAL">Critical</option>
                  <option value="HIGH">High</option>
                  <option value="MEDIUM">Medium</option>
                  <option value="LOW">Low</option>
                </select>

                <select
                  value={selectedStatus}
                  onChange={(e) => setSelectedStatus(e.target.value as SignalReviewStatus | '')}
                  className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-700 focus:border-indigo-500 focus:outline-none"
                >
                  <option value="">All Review Statuses</option>
                  <option value="PENDING_REVIEW">Pending Review</option>
                  <option value="INVESTIGATING">Investigating</option>
                  <option value="CONFIRMED_LEAD">Confirmed Lead</option>
                  <option value="DISMISSED_FALSE_POSITIVE">Dismissed</option>
                </select>
              </div>
            </div>
          </Card>

          <div className="space-y-3">
            {filteredSignals.length === 0 ? (
              <Card className="p-8 text-center text-slate-500">
                <Shield className="mx-auto h-8 w-8 text-slate-400" />
                <p className="mt-2 text-sm font-medium">No signals match current filter criteria.</p>
                <button
                  onClick={() => {
                    setSelectedType('')
                    setSelectedSeverity('')
                    setSelectedStatus('')
                    setSearch('')
                  }}
                  className="mt-3 text-xs font-semibold text-indigo-600 hover:text-indigo-700"
                >
                  Clear all filters
                </button>
              </Card>
            ) : (
              filteredSignals.map((signal) => {
                const isSelected = selectedSignal?.signal_id === signal.signal_id
                const statusTone = STATUS_TONES[signal.review_status]
                return (
                  <div
                    key={signal.signal_id}
                    onClick={() => setSelectedSignal(signal)}
                    className={cn(
                      'cursor-pointer rounded-xl border p-4 transition-all',
                      isSelected
                        ? 'border-indigo-500 bg-indigo-50/20 shadow-md ring-1 ring-indigo-500'
                        : 'border-slate-200 bg-white hover:border-slate-300 hover:shadow-sm',
                    )}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-mono text-xs font-bold text-slate-800">
                            {signal.signal_id}
                          </span>
                          <SeverityBadge severity={signal.severity} />
                          <span
                            className={cn(
                              'rounded-md border px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider',
                              statusTone.bg,
                              statusTone.text,
                              statusTone.border,
                            )}
                          >
                            {signal.review_status.replace('_', ' ')}
                          </span>
                          <span className="text-[11px] font-medium text-slate-400">
                            Confidence: {signal.confidence_score}%
                          </span>
                        </div>
                        <h4 className="mt-1.5 text-sm font-semibold text-slate-900">
                          {signal.title}
                        </h4>
                        <p className="mt-1 line-clamp-2 text-xs text-slate-600">
                          {signal.description}
                        </p>
                      </div>
                    </div>

                    <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 text-[11px] text-slate-500">
                      <div className="flex items-center gap-2">
                        <span className="font-medium text-slate-700">Affected:</span>
                        {signal.affected_dispute_ids.map((dId) => (
                          <span
                            key={dId}
                            onClick={(e) => {
                              e.stopPropagation()
                              onSelectDispute(dId)
                            }}
                            className="rounded bg-slate-100 px-1.5 py-0.5 font-mono font-medium text-slate-800 transition hover:bg-indigo-100 hover:text-indigo-700"
                          >
                            {dId}
                          </span>
                        ))}
                      </div>
                      <span className="text-slate-400 font-mono text-[10px]">
                        {signal.detection_rule}
                      </span>
                    </div>
                  </div>
                )
              })
            )}
          </div>
        </div>

        {/* Right Column: Signal Detail & Graph Links (5 cols) */}
        <div className="lg:col-span-5">
          {selectedSignal ? (
            <Card className="sticky top-6 p-5">
              <div className="flex items-start justify-between border-b border-slate-100 pb-4">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-xs font-bold text-slate-900">
                      {selectedSignal.signal_id}
                    </span>
                    <SeverityBadge severity={selectedSignal.severity} />
                  </div>
                  <h3 className="mt-1 text-base font-bold text-slate-900">
                    {selectedSignal.title}
                  </h3>
                  <p className="text-[11px] text-slate-500">
                    {SIGNAL_TYPE_LABELS[selectedSignal.signal_type]} • Detected {formatDateTime(selectedSignal.detected_at)}
                  </p>
                </div>
              </div>

              {/* Status Update Control */}
              <div className="mt-4 flex items-center justify-between rounded-lg bg-slate-50 p-3">
                <span className="text-xs font-semibold text-slate-700">Analyst Review Status:</span>
                <select
                  value={selectedSignal.review_status}
                  disabled={statusUpdating === selectedSignal.signal_id}
                  onChange={(e) => handleUpdateStatus(selectedSignal.signal_id, e.target.value as SignalReviewStatus)}
                  className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-800 focus:border-indigo-500 focus:outline-none disabled:opacity-50"
                >
                  <option value="PENDING_REVIEW">PENDING_REVIEW</option>
                  <option value="INVESTIGATING">INVESTIGATING</option>
                  <option value="CONFIRMED_LEAD">CONFIRMED_LEAD</option>
                  <option value="DISMISSED_FALSE_POSITIVE">DISMISSED_FALSE_POSITIVE</option>
                </select>
              </div>

              {/* Explanation & Reasoning */}
              <div className="mt-4 space-y-2">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                  Signal Summary & Explanation
                </h4>
                <p className="text-xs leading-relaxed text-slate-700">
                  {selectedSignal.explanation}
                </p>
              </div>

              {/* Involved Entities */}
              <div className="mt-4 space-y-3 rounded-lg border border-slate-100 bg-slate-50/50 p-3.5">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                  Connected Graph Entities
                </h4>
                <div className="space-y-1.5 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="text-slate-500">Disputes:</span>
                    <div className="flex flex-wrap gap-1.5">
                      {selectedSignal.affected_dispute_ids.map((id) => (
                        <button
                          key={id}
                          onClick={() => onSelectDispute(id)}
                          className="rounded bg-indigo-100 px-2 py-0.5 font-mono text-[11px] font-semibold text-indigo-800 hover:bg-indigo-200"
                        >
                          {id} ↗
                        </button>
                      ))}
                    </div>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-slate-500">Customers:</span>
                    <span className="font-mono font-medium text-slate-800">
                      {selectedSignal.affected_customer_ids.join(', ')}
                    </span>
                  </div>
                </div>
              </div>

              {/* Shared Indicators */}
              {Object.keys(selectedSignal.shared_indicators).length > 0 && (
                <div className="mt-4 space-y-2">
                  <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                    Shared Attributes / Rule Data
                  </h4>
                  <div className="rounded-lg bg-slate-900 p-3 font-mono text-[11px] text-emerald-400 overflow-x-auto">
                    <pre>{JSON.stringify(selectedSignal.shared_indicators, null, 2)}</pre>
                  </div>
                </div>
              )}

              {/* Grounded Evidence Citations */}
              {selectedSignal.citations.length > 0 && (
                <div className="mt-4 space-y-2">
                  <h4 className="text-xs font-bold uppercase tracking-wider text-slate-400">
                    Authoritative Citations ({selectedSignal.citations.length})
                  </h4>
                  <div className="space-y-1.5">
                    {selectedSignal.citations.map((c, i) => (
                      <div
                        key={i}
                        className="rounded-lg border border-slate-200 bg-white p-2.5 text-xs"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-semibold text-slate-800">{c.record_id}</span>
                          <span className="font-mono text-[10px] text-slate-400">{c.source_type}</span>
                        </div>
                        <p className="mt-1 text-[11px] italic text-slate-600">"{c.excerpt}"</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </Card>
          ) : (
            <Card className="p-8 text-center text-slate-400">
              <Network className="mx-auto h-8 w-8 text-slate-300" />
              <p className="mt-2 text-xs">Select any signal on the left to inspect multi-entity links and grounded citations.</p>
            </Card>
          )}
        </div>
      </div>
    </div>
  )
}
