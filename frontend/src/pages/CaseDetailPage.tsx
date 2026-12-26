import { useEffect, useState } from 'react'
import {
  AlertTriangle,
  ArrowLeft,
  Bot,
  CheckCircle2,
  CreditCard,
  FileDown,
  FilePlus2,
  GitCompare,
  History,
  Link2,
  MessageSquareQuote,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  TrendingUp,
  Truck,
  User,
} from 'lucide-react'
import { api } from '../api/client'
import type {
  CitationSourceType,
  DisputeDetailResponse,
  EvidenceType,
  HumanDecisionType,
  RecommendationAction,
  SourceCitation,
  SourceSnapshot,
} from '../types'
import {
  cn,
  formatCurrency,
  formatDateTime,
  labelDisputeType,
} from '../lib/format'
import {
  Card,
  ConfidenceBar,
  PriorityPill,
  RecommendationBadge,
  SectionHeader,
  SeverityBadge,
  StatusBadge,
} from '../components/ui/Primitives'
import { AddEvidenceModal } from '../components/investigation/AddEvidenceModal'
import { ReassessmentDiffBanner } from '../components/investigation/ReassessmentDiffBanner'
import { PromoVerificationPanel } from '../components/investigation/PromoVerificationPanel'
import { SourceEvidenceMatrix } from '../components/investigation/SourceEvidenceMatrix'
import { HumanApprovalPanel } from '../components/investigation/HumanApprovalPanel'
import { CitationChips } from '../components/investigation/CitationChips'
import { SourceRecordModal } from '../components/investigation/SourceRecordModal'
import { CaseAnalystChat } from '../components/investigation/CaseAnalystChat'
import { InvestigationTimeline } from '../components/investigation/InvestigationTimeline'
import { VersionComparisonModal } from '../components/investigation/VersionComparisonModal'
import { RelatedDisputesCard } from '../components/investigation/RelatedDisputesCard'

interface CaseDetailPageProps {
  disputeId: string
  onBack: () => void
  onDataChanged: () => void
}

export function CaseDetailPage({ disputeId, onBack, onDataChanged }: CaseDetailPageProps) {
  const [detail, setDetail] = useState<DisputeDetailResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [selectedVersion, setSelectedVersion] = useState<number | null>(null)
  const [showEvidenceModal, setShowEvidenceModal] = useState(false)
  const [showCopilot, setShowCopilot] = useState(false)
  const [showVersionComparison, setShowVersionComparison] = useState(false)
  const [comparisonPair, setComparisonPair] = useState<[number, number]>([1, 1])
  const [inspectTarget, setInspectTarget] = useState<{
    title: string
    subtitle?: string
    sourceType?: CitationSourceType
    recordIds: string[]
    rawData: unknown
    highlightCitation?: SourceCitation | null
    snapshot?: SourceSnapshot | null
  } | null>(null)
  const [busy, setBusy] = useState(false)
  const [downloadingPdf, setDownloadingPdf] = useState(false)
  const [toast, setToast] = useState<string | null>(null)

  const load = async (selectLatest = false) => {
    setLoading(true)
    setError('')
    try {
      const res = await api.getDisputeDetail(disputeId)
      setDetail(res)
      if (selectLatest || selectedVersion === null) {
        setSelectedVersion(res.latest_investigation?.version ?? null)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load case')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    setSelectedVersion(null)
    void load(true)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [disputeId])

  const showNotice = (msg: string) => {
    setToast(msg)
    window.setTimeout(() => setToast(null), 4500)
  }

  const handleDownloadPdf = async () => {
    setDownloadingPdf(true)
    try {
      await api.downloadReportPdf(disputeId)
      showNotice('Investigation PDF report downloaded successfully.')
    } catch (err) {
      showNotice(err instanceof Error ? err.message : 'Failed to download report PDF')
    } finally {
      setDownloadingPdf(false)
    }
  }

  const handleAddEvidence = async (payload: {
    evidence_type: EvidenceType
    title: string
    source_name: string
    submitted_by: string
    summary: string
    structured_data: Record<string, unknown>
    trust_level: 'LOW' | 'MEDIUM' | 'HIGH'
  }) => {
    setBusy(true)
    try {
      const res = await api.addEvidence(disputeId, payload)
      setShowEvidenceModal(false)
      await load(true)
      onDataChanged()
      if (res.investigation?.diff_from_previous) {
        showNotice(`Reassessed to v${res.investigation.version}: ${res.investigation.diff_from_previous.summary}`)
      } else {
        showNotice('New evidence attached and case reassessed.')
      }
    } finally {
      setBusy(false)
    }
  }

  const handleReinvestigate = async () => {
    setBusy(true)
    try {
      const run = await api.reinvestigate(disputeId)
      await load(true)
      onDataChanged()
      showNotice(`Re-investigation v${run.version} complete (${run.confidence_score}% confidence).`)
    } finally {
      setBusy(false)
    }
  }

  const handleApprove = async (payload: {
    decision: HumanDecisionType
    final_action?: RecommendationAction
    final_amount?: number
    reviewer_name: string
    reviewer_role: string
    note: string
  }) => {
    setBusy(true)
    try {
      const record = await api.submitApproval(disputeId, payload)
      await load(true)
      onDataChanged()
      showNotice(`Human decision recorded: ${record.final_action} (${formatCurrency(record.final_amount)}).`)
    } finally {
      setBusy(false)
    }
  }

  if (loading && !detail) {
    return (
      <div className="flex h-64 items-center justify-center">
        <div className="flex items-center gap-2 text-sm text-slate-500">
          <RefreshCw className="h-4 w-4 animate-spin text-indigo-600" />
          Loading independent evidence sources…
        </div>
      </div>
    )
  }

  if (error || !detail) {
    return (
      <Card className="p-8 text-center">
        <p className="text-sm font-medium text-rose-600">{error || 'Case not found.'}</p>
        <button onClick={onBack} className="mt-4 text-xs font-semibold text-indigo-600 hover:underline">
          ← Back to Queue
        </button>
      </Card>
    )
  }

  const { dispute, customer, receipt, transaction, merchant_log, promo_offer, secondary_promo_offer, evidence, investigations } = detail
  const activeRun =
    investigations.find((r) => r.version === selectedVersion) ?? detail.latest_investigation

  if (!activeRun) return null

  const openSnapshot = (snapshot: SourceSnapshot) => {
    const typeMap: Record<string, CitationSourceType> = {
      payment_ledger: 'PAYMENT_LEDGER',
      receipt_bill: 'RECEIPT',
      promo_catalog: 'PROMO_CATALOG',
      merchant_log: 'MERCHANT_LOG',
      customer_profile: 'CUSTOMER_PROFILE',
      supplemental_evidence: 'SUPPLEMENTAL_EVIDENCE',
    }
    setInspectTarget({
      title: snapshot.source_label,
      subtitle: `Underlying raw source record(s) for ${dispute.dispute_id}`,
      sourceType: typeMap[snapshot.source_key],
      recordIds: snapshot.record_ids ?? [],
      rawData: snapshot.raw_record ?? snapshot.key_fields,
      snapshot,
      highlightCitation: null,
    })
  }

  const openCitation = (citation: SourceCitation) => {
    switch (citation.source_type) {
      case 'PAYMENT_LEDGER':
        setInspectTarget({
          title: 'Payment Ledger Record',
          subtitle: `Gateway entries & settlement totals for ${dispute.order_id}`,
          sourceType: 'PAYMENT_LEDGER',
          recordIds: [transaction.transaction_id, ...transaction.entries.map((e) => e.entry_id)],
          rawData: transaction,
          highlightCitation: citation,
        })
        break
      case 'RECEIPT':
        setInspectTarget({
          title: 'Receipt & Invoice Record',
          subtitle: `Itemized bill & document metadata for ${dispute.order_id}`,
          sourceType: 'RECEIPT',
          recordIds: [receipt.receipt_id],
          rawData: receipt,
          highlightCitation: citation,
        })
        break
      case 'PROMO_CATALOG':
        setInspectTarget({
          title: 'Promotional Rules Record',
          subtitle: `Offer terms & conditions referenced by ${dispute.dispute_id}`,
          sourceType: 'PROMO_CATALOG',
          recordIds: [
            promo_offer?.promo_code,
            secondary_promo_offer?.promo_code,
          ].filter((x): x is string => Boolean(x)),
          rawData:
            citation.record_id === secondary_promo_offer?.promo_code
              ? secondary_promo_offer
              : promo_offer ?? { code: citation.record_id },
          highlightCitation: citation,
        })
        break
      case 'MERCHANT_LOG':
        setInspectTarget({
          title: 'Merchant & Carrier Log Record',
          subtitle: `POS, fulfillment, delivery & device signals for ${dispute.order_id}`,
          sourceType: 'MERCHANT_LOG',
          recordIds: [merchant_log.log_id],
          rawData: merchant_log,
          highlightCitation: citation,
        })
        break
      case 'CUSTOMER_PROFILE':
        setInspectTarget({
          title: 'Customer Risk & History Record',
          subtitle: `Account profile and dispute velocity for ${customer.customer_id}`,
          sourceType: 'CUSTOMER_PROFILE',
          recordIds: [customer.customer_id],
          rawData: customer,
          highlightCitation: citation,
        })
        break
      case 'SUPPLEMENTAL_EVIDENCE': {
        const matched = evidence.find((e) => e.evidence_id === citation.record_id)
        setInspectTarget({
          title: matched ? matched.title : 'Supplemental Evidence Records',
          subtitle: `Artifact submitted after initial intake`,
          sourceType: 'SUPPLEMENTAL_EVIDENCE',
          recordIds: matched ? [matched.evidence_id] : evidence.map((e) => e.evidence_id),
          rawData: matched ?? evidence,
          highlightCitation: citation,
        })
        break
      }
      case 'DISPUTE':
      default:
        setInspectTarget({
          title: 'Dispute Claim Record',
          subtitle: `Intake record for ${dispute.dispute_id}`,
          sourceType: 'DISPUTE',
          recordIds: [dispute.dispute_id],
          rawData: dispute,
          highlightCitation: citation,
        })
    }
  }

  return (
    <div className="space-y-5">
      {/* Toast notice */}
      {toast && (
        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-medium text-emerald-900 shadow-sm">
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
          <span>{toast}</span>
        </div>
      )}

      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-2">
          <button
            onClick={onBack}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-slate-900"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Dispute Queue
          </button>
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="font-mono text-lg font-bold text-indigo-700">{dispute.dispute_id}</span>
            <PriorityPill priority={dispute.priority} />
            <StatusBadge status={dispute.status} />
            <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
              {labelDisputeType(dispute.dispute_type)}
            </span>
          </div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900">{dispute.title}</h1>
          <p className="text-xs text-slate-500">
            {dispute.customer_name} ({dispute.customer_id}) • {dispute.merchant_name} • Order{' '}
            <span className="font-mono">{dispute.order_id}</span> • Claimed{' '}
            <span className="font-mono font-semibold text-slate-800">
              {formatCurrency(dispute.claimed_amount)}
            </span>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleDownloadPdf}
            disabled={downloadingPdf || busy}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50 disabled:opacity-50"
            title="Download comprehensive PDF investigation report"
          >
            {downloadingPdf ? (
              <RefreshCw className="h-3.5 w-3.5 animate-spin text-indigo-600" />
            ) : (
              <FileDown className="h-3.5 w-3.5 text-indigo-600" />
            )}
            <span>{downloadingPdf ? 'Generating PDF...' : 'Download Investigation Report'}</span>
          </button>
          <button
            type="button"
            onClick={() => setShowCopilot((prev) => !prev)}
            className={cn(
              'inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold shadow-sm transition',
              showCopilot
                ? 'bg-sky-600 text-white hover:bg-sky-700'
                : 'border border-sky-300 bg-sky-50 text-sky-800 hover:bg-sky-100'
            )}
          >
            <Bot className="h-3.5 w-3.5" />
            <span>{showCopilot ? 'Close Copilot' : 'Ask Copilot'}</span>
          </button>
          <button
            onClick={handleReinvestigate}
            disabled={busy}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw className={cn('h-3.5 w-3.5', busy && 'animate-spin')} />
            Re-run Analysis
          </button>
          <button
            onClick={() => setShowEvidenceModal(true)}
            disabled={busy}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:opacity-50"
          >
            <FilePlus2 className="h-3.5 w-3.5" />
            Add Evidence & Reassess
          </button>
        </div>
      </div>

      {/* Version Timeline Switcher */}
      {investigations.length > 1 && (
        <Card className="flex flex-wrap items-center justify-between gap-3 px-5 py-3">
          <div className="flex items-center gap-2 text-xs font-semibold text-slate-700">
            <History className="h-4 w-4 text-indigo-600" />
            Investigation Version History:
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {investigations.map((run) => (
              <button
                key={run.run_id}
                onClick={() => setSelectedVersion(run.version)}
                className={cn(
                  'rounded-lg px-3 py-1.5 font-mono text-xs font-semibold transition',
                  activeRun.version === run.version
                    ? 'bg-slate-900 text-white'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200',
                )}
              >
                v{run.version} • {run.confidence_score}%
              </button>
            ))}
            <button
              type="button"
              onClick={() => {
                setComparisonPair([1, investigations.length])
                setShowVersionComparison(true)
              }}
              className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1.5 font-mono text-xs font-bold text-indigo-700 hover:bg-indigo-100 transition shadow-2xs"
            >
              <GitCompare className="h-3.5 w-3.5" />
              Compare (v1 vs v{investigations.length})
            </button>
          </div>
        </Card>
      )}

      {/* Reassessment Diff Banner */}
      {activeRun.diff_from_previous && (
        <ReassessmentDiffBanner diff={activeRun.diff_from_previous} />
      )}

      {/* Top Row: Executive AI Recommendation + Human Approval Gate */}
      <div className="grid gap-5 xl:grid-cols-12">
        <Card className="overflow-hidden xl:col-span-7">
          <SectionHeader
            icon={<Sparkles className="h-4 w-4 text-indigo-600" />}
            title={`Agent Recommendation (v${activeRun.version})`}
            subtitle={`Provider: ${activeRun.provider} • ${formatDateTime(activeRun.created_at)}${
              activeRun.provider_telemetry?.latency_ms != null
                ? ` • ${activeRun.provider_telemetry.latency_ms}ms`
                : ''
            }`}
            action={
              <div className="flex flex-wrap items-center gap-2">
                {activeRun.provider_telemetry && (
                  <span
                    title={
                      activeRun.provider_telemetry.fallback_reason
                        ? `Fallback reason: ${activeRun.provider_telemetry.fallback_reason}`
                        : `Mode: ${activeRun.provider_telemetry.provider_mode}`
                    }
                    className={cn(
                      'rounded-md px-2 py-0.5 font-mono text-[10px] font-bold ring-1 ring-inset',
                      activeRun.provider_telemetry.provider_mode === 'VERTEX_GEMINI'
                        ? 'bg-indigo-50 text-indigo-700 ring-indigo-200'
                        : activeRun.provider_telemetry.provider_mode === 'VERTEX_GEMINI_FALLBACK'
                        ? 'bg-amber-50 text-amber-800 ring-amber-300'
                        : 'bg-slate-100 text-slate-700 ring-slate-200',
                    )}
                  >
                    {activeRun.provider_telemetry.provider_mode}
                  </span>
                )}
                <RecommendationBadge action={activeRun.recommendation} />
              </div>
            }
          />
          <div className="space-y-5 p-5">
            <div className="grid gap-4 sm:grid-cols-3">
              <div className="rounded-xl bg-slate-50 p-3.5 ring-1 ring-slate-200/70">
                <p className="text-[11px] font-medium text-slate-500">Recommended Payout</p>
                <p className="mt-1 font-mono text-2xl font-bold text-slate-900">
                  {formatCurrency(activeRun.recommended_amount)}
                </p>
                <p className="mt-0.5 text-[11px] text-slate-500">
                  vs {formatCurrency(dispute.claimed_amount)} claimed
                </p>
              </div>
              <div className="rounded-xl bg-slate-50 p-3.5 ring-1 ring-slate-200/70">
                <p className="text-[11px] font-medium text-slate-500">Confidence Score</p>
                <div className="mt-2">
                  <ConfidenceBar score={activeRun.confidence_score} />
                </div>
                <p className="mt-1.5 font-mono text-[11px] font-semibold text-slate-600">
                  Tier: {activeRun.confidence_label}
                </p>
              </div>
              <div className="rounded-xl bg-slate-50 p-3.5 ring-1 ring-slate-200/70">
                <p className="text-[11px] font-medium text-slate-500">Fraud / Risk Score</p>
                <p
                  className={cn(
                    'mt-1 font-mono text-2xl font-bold',
                    activeRun.risk_score >= 60
                      ? 'text-rose-600'
                      : activeRun.risk_score >= 30
                      ? 'text-amber-600'
                      : 'text-emerald-600',
                  )}
                >
                  {activeRun.risk_score}/100
                </p>
                <p className="mt-0.5 text-[11px] text-slate-500">
                  {activeRun.suspicious_patterns.length} pattern signal(s)
                </p>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200/80 bg-white p-4">
              <p className="text-sm font-medium leading-relaxed text-slate-800">
                {activeRun.executive_summary}
              </p>
              <ul className="mt-3 space-y-1.5">
                {activeRun.rationale_points.map((pt, idx) => (
                  <li key={idx} className="flex items-start gap-2 text-xs text-slate-600">
                    <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-indigo-500" />
                    <span>{pt}</span>
                  </li>
                ))}
              </ul>
              {activeRun.recommendation_citations && activeRun.recommendation_citations.length > 0 && (
                <div className="mt-4 border-t border-slate-100 pt-3">
                  <div className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                    <Link2 className="h-3 w-3 text-indigo-500" />
                    Traced Recommendation Citations ({activeRun.recommendation_citations.length} records/fields — click any to inspect)
                  </div>
                  <CitationChips
                    citations={activeRun.recommendation_citations}
                    onInspectCitation={openCitation}
                  />
                </div>
              )}
            </div>

            {/* Transparent confidence factors */}
            <div>
              <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <TrendingUp className="h-3.5 w-3.5" />
                Confidence Score Breakdown
              </div>
              <div className="space-y-1.5">
                {activeRun.confidence_factors.map((f, i) => (
                  <div
                    key={i}
                    className="rounded-lg border border-slate-100 bg-slate-50/80 px-3 py-2 text-xs"
                  >
                    <div className="flex items-center justify-between gap-3">
                      <div className="min-w-0">
                        <span className="font-semibold text-slate-800">{f.factor}</span>
                        <span className="ml-2 text-slate-500">{f.reason}</span>
                      </div>
                      <span
                        className={cn(
                          'shrink-0 rounded px-2 py-0.5 font-mono text-[11px] font-bold',
                          f.direction === 'BASE'
                            ? 'bg-slate-200 text-slate-700'
                            : f.direction === 'UP'
                            ? 'bg-emerald-100 text-emerald-700'
                            : 'bg-rose-100 text-rose-700',
                        )}
                      >
                        {f.direction === 'BASE' ? f.delta : `${f.delta >= 0 ? '+' : ''}${f.delta}`}
                      </span>
                    </div>
                    <CitationChips citations={f.citations} onInspectCitation={openCitation} compact />
                  </div>
                ))}
              </div>
            </div>
          </div>
        </Card>

        <div className="space-y-5 xl:col-span-5">
          <HumanApprovalPanel
            dispute={dispute}
            investigation={activeRun}
            submitting={busy}
            onApprove={handleApprove}
          />

          {/* Party Statements */}
          <Card className="p-5">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
              <MessageSquareQuote className="h-3.5 w-3.5" />
              Case Statements
            </div>
            <div className="mt-3 space-y-3 text-xs">
              <div className="rounded-lg bg-slate-50 p-3 ring-1 ring-slate-200/70">
                <p className="font-semibold text-slate-800">Customer ({dispute.customer_name})</p>
                <p className="mt-1 text-slate-600">"{dispute.customer_statement}"</p>
              </div>
              {dispute.merchant_initial_response && (
                <div className="rounded-lg bg-slate-50 p-3 ring-1 ring-slate-200/70">
                  <p className="font-semibold text-slate-800">Merchant ({dispute.merchant_name})</p>
                  <p className="mt-1 text-slate-600">"{dispute.merchant_initial_response}"</p>
                </div>
              )}
            </div>
          </Card>
        </div>
      </div>

      {/* Promo & Bill Verification */}
      <PromoVerificationPanel
        receipt={receipt}
        transaction={transaction}
        verification={activeRun.promo_verification}
        onInspectCitation={openCitation}
      />

      {/* Conflicts & Suspicious Patterns */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card className="overflow-hidden">
          <SectionHeader
            icon={<AlertTriangle className="h-4 w-4 text-amber-600" />}
            title={`Conflicting Evidence (${activeRun.conflicts.length})`}
            subtitle="Direct contradictions flagged between independent data sources"
          />
          <div className="space-y-3 p-5">
            {activeRun.conflicts.map((c) => (
              <div key={c.conflict_id} className="rounded-xl border border-amber-200/80 bg-amber-50/30 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-900">{c.title}</span>
                  <SeverityBadge severity={c.severity} />
                </div>
                <p className="mt-1.5 text-xs text-slate-600">{c.description}</p>
                <div className="mt-3 grid gap-2 sm:grid-cols-2">
                  <div className="rounded-lg bg-white p-2.5 ring-1 ring-slate-200/80">
                    <p className="text-[10px] font-semibold uppercase text-slate-400">{c.source_a}</p>
                    <p className="mt-0.5 font-mono text-xs font-medium text-slate-800">
                      {c.source_a_value}
                    </p>
                  </div>
                  <div className="rounded-lg bg-white p-2.5 ring-1 ring-slate-200/80">
                    <p className="text-[10px] font-semibold uppercase text-slate-400">{c.source_b}</p>
                    <p className="mt-0.5 font-mono text-xs font-medium text-slate-800">
                      {c.source_b_value}
                    </p>
                  </div>
                </div>
                <CitationChips citations={c.citations} onInspectCitation={openCitation} />
              </div>
            ))}
            {activeRun.conflicts.length === 0 && (
              <div className="flex items-center gap-2 rounded-lg bg-emerald-50 p-4 text-xs text-emerald-800">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                No unresolved cross-source conflicts detected.
              </div>
            )}
          </div>
        </Card>

        <Card className="overflow-hidden">
          <SectionHeader
            icon={<ShieldAlert className="h-4 w-4 text-rose-600" />}
            title={`Suspicious Patterns & Risk Signals (${activeRun.suspicious_patterns.length})`}
            subtitle="Automated anomaly checks across metadata, velocity, device & promo behavior"
          />
          <div className="space-y-3 p-5">
            {activeRun.suspicious_patterns.map((p) => (
              <div key={p.pattern_id} className="rounded-xl border border-rose-200/80 bg-rose-50/30 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-900">{p.title}</span>
                  <div className="flex items-center gap-1.5">
                    <span className="rounded bg-white px-1.5 py-0.5 font-mono text-[10px] font-bold text-rose-700 ring-1 ring-rose-200">
                      +{p.score_impact} risk
                    </span>
                    <SeverityBadge severity={p.severity} />
                  </div>
                </div>
                <p className="mt-1.5 text-xs text-slate-600">{p.description}</p>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {p.evidence_points.map((ep, i) => (
                    <span
                      key={i}
                      className="rounded bg-white px-2 py-0.5 font-mono text-[10px] text-slate-600 ring-1 ring-slate-200"
                    >
                      {ep}
                    </span>
                  ))}
                </div>
                <CitationChips citations={p.citations} onInspectCitation={openCitation} />
              </div>
            ))}
            {activeRun.suspicious_patterns.length === 0 && (
              <div className="flex items-center gap-2 rounded-lg bg-emerald-50 p-4 text-xs text-emerald-800">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                No suspicious fraud or abuse patterns detected for this case.
              </div>
            )}
          </div>
        </Card>
      </div>

      {/* Multi-Source Evidence Matrix */}
      <SourceEvidenceMatrix
        snapshots={activeRun.source_snapshots}
        onInspectSource={openSnapshot}
      />

      {/* Underlying Source Records & Metadata Inspector */}
      <div className="grid gap-5 lg:grid-cols-2">
        {/* Individual Transaction Entries & Gateway Refs */}
        <Card className="overflow-hidden">
          <SectionHeader
            icon={<CreditCard className="h-4 w-4 text-indigo-600" />}
            title={`Payment Ledger Entries (${transaction.transaction_id})`}
            subtitle={`${transaction.payment_method} • ${transaction.entries.length} ledger entry(ies)`}
          />
          <div className="space-y-3 p-5">
            {transaction.entries.map((entry) => (
              <div
                key={entry.entry_id}
                className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono font-bold text-indigo-700">{entry.entry_id}</span>
                    <span className="rounded bg-white px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-700 ring-1 ring-slate-200">
                      {entry.type}
                    </span>
                    <span
                      className={cn(
                        'rounded px-1.5 py-0.5 font-mono text-[10px] font-bold',
                        entry.status === 'SETTLED'
                          ? 'bg-emerald-100 text-emerald-800'
                          : entry.status === 'PENDING_AUTH'
                          ? 'bg-amber-100 text-amber-800'
                          : 'bg-slate-200 text-slate-700',
                      )}
                    >
                      {entry.status}
                    </span>
                  </div>
                  <span className="font-mono text-sm font-bold text-slate-900">
                    {formatCurrency(entry.amount, entry.currency)}
                  </span>
                </div>
                <div className="mt-2 grid gap-1.5 font-mono text-[11px] text-slate-600 sm:grid-cols-2">
                  <span>
                    Gateway Ref: <strong className="text-slate-800">{entry.gateway_ref}</strong>
                  </span>
                  <span>Time: {formatDateTime(entry.timestamp)}</span>
                  {entry.expires_at && (
                    <span className="text-amber-700 sm:col-span-2">
                      Hold Expires: {formatDateTime(entry.expires_at)}
                    </span>
                  )}
                </div>
                {entry.note && <p className="mt-1.5 text-[11px] text-slate-600">{entry.note}</p>}
              </div>
            ))}

            {/* Receipt metadata */}
            <div className="rounded-xl border border-slate-200 bg-white p-3.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-900">
                  Receipt Document Metadata ({receipt.receipt_id})
                </span>
                <span
                  className={cn(
                    'rounded px-1.5 py-0.5 font-mono text-[10px] font-bold',
                    receipt.document_metadata.hash_verified !== false
                      ? 'bg-emerald-100 text-emerald-800'
                      : 'bg-rose-100 text-rose-800',
                  )}
                >
                  {receipt.document_metadata.hash_verified !== false ? 'HASH VERIFIED' : 'HASH FAILED'}
                </span>
              </div>
              <div className="mt-2 space-y-1 font-mono text-[11px] text-slate-600">
                {Object.entries(receipt.document_metadata).map(([k, v]) => (
                  <div key={k} className="flex items-center justify-between gap-2">
                    <span className="text-slate-500">{k}</span>
                    <span
                      className={cn(
                        'font-medium',
                        k === 'edited_pdf_software' && v ? 'text-rose-700 font-bold' : 'text-slate-800',
                      )}
                    >
                      {v === null || v === undefined ? 'null' : String(v)}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </Card>

        {/* Merchant Logs & Customer Identifiers */}
        <Card className="overflow-hidden">
          <SectionHeader
            icon={<Truck className="h-4 w-4 text-indigo-600" />}
            title={`Merchant Log (${merchant_log.log_id}) & Customer (${customer.customer_id})`}
            subtitle="Fulfillment notes, device telemetry, and customer account identifiers"
          />
          <div className="space-y-4 p-5 text-xs">
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-semibold text-slate-900">Fulfillment & Carrier Telemetry</span>
                <span className="font-mono text-[10px] font-bold text-slate-600">
                  {merchant_log.fulfillment_status}
                </span>
              </div>
              <div className="mt-2 grid gap-1.5 font-mono text-[11px] text-slate-600 sm:grid-cols-2">
                <span>POS Total: <strong className="text-slate-800">{formatCurrency(merchant_log.pos_recorded_total)}</strong></span>
                <span>Carrier: <strong className="text-slate-800">{merchant_log.carrier ?? 'N/A'}</strong></span>
                <span>Tracking: <strong className="text-slate-800">{merchant_log.tracking_number ?? 'N/A'}</strong></span>
                <span>Delivery: <strong className="text-slate-800">{merchant_log.delivery_status ?? 'N/A'}</strong></span>
                <span>Signature: <strong className="text-slate-800">{merchant_log.signature_captured ? 'Yes' : 'No'}</strong></span>
                <span>Photo: <strong className="text-slate-800">{merchant_log.doorstep_photo ? 'Yes' : 'No'}</strong></span>
                {merchant_log.gps_distance_meters !== null && merchant_log.gps_distance_meters !== undefined && (
                  <span>GPS Offset: <strong className="text-slate-800">{merchant_log.gps_distance_meters}m</strong></span>
                )}
                {merchant_log.checkout_promo_validated && (
                  <span>Promo Validated: <strong className="text-slate-800">{merchant_log.checkout_promo_validated}</strong></span>
                )}
              </div>
              {merchant_log.rejected_promo_reason && (
                <p className="mt-2 rounded bg-rose-50 px-2.5 py-1.5 text-[11px] font-medium text-rose-700 ring-1 ring-rose-200">
                  {merchant_log.rejected_promo_reason}
                </p>
              )}
              {merchant_log.gateway_notes.length > 0 && (
                <ul className="mt-2.5 space-y-1 border-t border-slate-200 pt-2 text-[11px] text-slate-600">
                  {merchant_log.gateway_notes.map((n, i) => (
                    <li key={i}>• {n}</li>
                  ))}
                </ul>
              )}
              <div className="mt-2.5 flex flex-wrap gap-2 border-t border-slate-200 pt-2 font-mono text-[10px] text-slate-600">
                {Object.entries(merchant_log.device_signals).map(([k, v]) => (
                  <span key={k} className="rounded bg-white px-2 py-0.5 ring-1 ring-slate-200">
                    {k}: <strong>{String(v)}</strong>
                  </span>
                ))}
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-3.5">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-1.5 font-semibold text-slate-900">
                  <User className="h-3.5 w-3.5 text-slate-500" />
                  Customer Identifiers ({customer.customer_id})
                </div>
                <span
                  className={cn(
                    'rounded px-1.5 py-0.5 font-mono text-[10px] font-bold',
                    customer.risk_tier === 'HIGH'
                      ? 'bg-rose-100 text-rose-800'
                      : customer.risk_tier === 'MEDIUM'
                      ? 'bg-amber-100 text-amber-800'
                      : 'bg-emerald-100 text-emerald-800',
                  )}
                >
                  {customer.risk_tier} RISK
                </span>
              </div>
              <div className="mt-2 grid gap-1.5 font-mono text-[11px] text-slate-600 sm:grid-cols-2">
                <span>Email: <strong className="text-slate-800">{customer.email}</strong></span>
                <span>Member Since: <strong className="text-slate-800">{customer.member_since}</strong></span>
                <span>Orders: <strong className="text-slate-800">{customer.total_orders}</strong></span>
                <span>Lifetime Spend: <strong className="text-slate-800">{formatCurrency(customer.lifetime_spend)}</strong></span>
                <span>Prior Disputes: <strong className="text-slate-800">{customer.prior_disputes_count}</strong></span>
                <span>Disputes (60d): <strong className="text-slate-800">{customer.disputes_last_60_days}</strong></span>
              </div>
              {customer.account_flags.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {customer.account_flags.map((flag) => (
                    <span
                      key={flag}
                      className="rounded bg-rose-50 px-2 py-0.5 font-mono text-[10px] font-bold text-rose-700 ring-1 ring-rose-200"
                    >
                      {flag}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </div>
        </Card>
      </div>

      {/* Supplemental Evidence Log */}
      {evidence.length > 0 && (
        <Card className="overflow-hidden">
          <SectionHeader
            icon={<FilePlus2 className="h-4 w-4 text-indigo-600" />}
            title={`Supplemental Evidence Attached (${evidence.length})`}
            subtitle="All attached evidence IDs incorporated into the latest investigation run"
            action={
              <div className="flex flex-wrap gap-1.5">
                {evidence.map((ev) => (
                  <span
                    key={ev.evidence_id}
                    className="rounded bg-indigo-50 px-2 py-0.5 font-mono text-[10px] font-bold text-indigo-700 ring-1 ring-indigo-200"
                  >
                    {ev.evidence_id}
                  </span>
                ))}
              </div>
            }
          />
          <div className="divide-y divide-slate-100">
            {evidence.map((ev) => (
              <div key={ev.evidence_id} className="flex flex-wrap items-start justify-between gap-4 p-5">
                <div className="max-w-3xl">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-indigo-700">{ev.evidence_id}</span>
                    <span className="rounded bg-indigo-50 px-2 py-0.5 font-mono text-[10px] font-semibold text-indigo-700">
                      {ev.evidence_type}
                    </span>
                    <span className="rounded bg-emerald-50 px-2 py-0.5 font-mono text-[10px] font-semibold text-emerald-700">
                      Trust: {ev.trust_level}
                    </span>
                  </div>
                  <h4 className="mt-1 text-sm font-semibold text-slate-900">{ev.title}</h4>
                  <p className="mt-1 text-xs text-slate-600">{ev.summary}</p>
                </div>
                <div className="text-right text-[11px] text-slate-500">
                  <div className="font-medium text-slate-700">{ev.source_name}</div>
                  <div>{ev.submitted_by}</div>
                  <div className="font-mono">{formatDateTime(ev.submitted_at)}</div>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Cross-Dispute Fraud Intelligence & Related Cases */}
      <RelatedDisputesCard
        disputeId={dispute.dispute_id}
        onInspectCitation={openCitation}
      />

      {/* Investigation Timeline & Reassessment History */}
      <InvestigationTimeline
        disputeId={dispute.dispute_id}
        investigations={investigations}
        onInspectCitation={openCitation}
        onOpenVersionComparison={(v1, v2) => {
          setComparisonPair([v1, v2])
          setShowVersionComparison(true)
        }}
      />

      {showVersionComparison && (
        <VersionComparisonModal
          disputeId={dispute.dispute_id}
          investigations={investigations}
          initialV1={comparisonPair[0]}
          initialV2={comparisonPair[1]}
          onClose={() => setShowVersionComparison(false)}
          onInspectCitation={openCitation}
        />
      )}

      {showEvidenceModal && (
        <AddEvidenceModal
          disputeId={dispute.dispute_id}
          templates={detail.evidence_templates}
          submitting={busy}
          onClose={() => setShowEvidenceModal(false)}
          onSubmit={handleAddEvidence}
        />
      )}

      {inspectTarget && (
        <SourceRecordModal
          title={inspectTarget.title}
          subtitle={inspectTarget.subtitle}
          sourceType={inspectTarget.sourceType}
          recordIds={inspectTarget.recordIds}
          rawData={inspectTarget.rawData}
          highlightCitation={inspectTarget.highlightCitation}
          snapshot={inspectTarget.snapshot}
          onClose={() => setInspectTarget(null)}
        />
      )}

      {/* Floating Copilot Re-open Button when collapsed */}
      {!showCopilot && (
        <button
          type="button"
          onClick={() => setShowCopilot(true)}
          className="fixed bottom-6 right-6 z-30 inline-flex items-center gap-2 rounded-full bg-gradient-to-r from-sky-600 to-indigo-600 px-4 py-2.5 text-xs font-bold text-white shadow-xl shadow-sky-600/30 hover:scale-105 transition"
        >
          <Bot className="h-4 w-4" />
          <span>Ask ProofPilot Copilot</span>
        </button>
      )}

      {/* Sliding Copilot Drawer */}
      {showCopilot && (
        <div className="fixed inset-y-0 right-0 z-40 flex w-full max-w-lg flex-col bg-slate-900 shadow-2xl transition-all duration-300">
          <CaseAnalystChat
            disputeId={dispute.dispute_id}
            detail={detail}
            onInspectCitation={openCitation}
            onClose={() => setShowCopilot(false)}
            isDrawer
          />
        </div>
      )}
    </div>
  )
}
