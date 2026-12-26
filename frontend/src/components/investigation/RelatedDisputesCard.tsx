import { useEffect, useState } from 'react'
import {
  ArrowUpRight,
  Network,
  RefreshCw,
  Shield,
  ShieldCheck,
} from 'lucide-react'
import { api } from '../../api/client'
import type {
  RelatedDisputesResponse,
  SourceCitation,
} from '../../types'
import { formatCurrency, formatDateTime, labelDisputeType } from '../../lib/format'
import { Card, SectionHeader, SeverityBadge } from '../ui/Primitives'
import { CitationChips } from './CitationChips'

interface RelatedDisputesCardProps {
  disputeId: string
  onSelectDispute?: (id: string) => void
  onInspectCitation?: (citation: SourceCitation) => void
}

export function RelatedDisputesCard({
  disputeId,
  onSelectDispute,
  onInspectCitation,
}: RelatedDisputesCardProps) {
  const [data, setData] = useState<RelatedDisputesResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    const fetchRelated = async () => {
      setLoading(true)
      setError('')
      try {
        const res = await api.getRelatedDisputes(disputeId)
        if (active) setData(res)
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : 'Failed to load related intelligence')
      } finally {
        if (active) setLoading(false)
      }
    }
    void fetchRelated()
    return () => {
      active = false
    }
  }, [disputeId])

  if (loading) {
    return (
      <Card className="p-5">
        <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
          <RefreshCw className="h-3.5 w-3.5 animate-spin text-indigo-600" />
          Querying cross-dispute fraud intelligence graph…
        </div>
      </Card>
    )
  }

  if (error || !data) {
    return null
  }

  const hasSignals = data.signals.length > 0
  const hasRelated = data.dispute_summaries.length > 0

  return (
    <Card className="overflow-hidden">
      <SectionHeader
        icon={<Network className="h-4 w-4 text-indigo-600" />}
        title="Cross-Dispute Intelligence & Related Leads"
        subtitle="Explainable link analysis across customers, merchants, devices, and repeat claims"
        action={
          <span className="rounded bg-indigo-50 px-2 py-0.5 font-mono text-[10px] font-bold text-indigo-700 ring-1 ring-indigo-200">
            {hasSignals || hasRelated
              ? `${data.signals.length} Signal(s) • ${data.dispute_summaries.length} Linked Case(s)`
              : 'Clear Graph'}
          </span>
        }
      />

      <div className="space-y-4 p-5">
        {/* Safeguard notice */}
        <div className="flex items-start gap-2.5 rounded-lg border border-slate-100 bg-slate-50/80 p-3 text-[11px] text-slate-600">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-indigo-600" />
          <span>
            <strong>Ethical Guardrail:</strong> Shared identifiers and pattern signals are investigative leads. They require human analyst validation and never constitute automatic proof of fraud.
          </span>
        </div>

        {/* Signals Section */}
        {hasSignals ? (
          <div className="space-y-3">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Active Cross-Dispute Signals ({data.signals.length})
            </h4>
            <div className="grid gap-3 sm:grid-cols-2">
              {data.signals.map((sig) => (
                <div
                  key={sig.signal_id}
                  className="rounded-xl border border-slate-200 bg-white p-3.5 shadow-2xs"
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-slate-900">
                      {sig.signal_id}
                    </span>
                    <SeverityBadge severity={sig.severity} />
                  </div>
                  <h5 className="mt-1 text-xs font-bold text-slate-800">{sig.title}</h5>
                  <p className="mt-1 text-[11px] leading-relaxed text-slate-600">{sig.description}</p>
                  
                  {sig.citations && sig.citations.length > 0 && onInspectCitation && (
                    <div className="mt-2.5 border-t border-slate-100 pt-2">
                      <CitationChips
                        citations={sig.citations}
                        onInspectCitation={onInspectCitation}
                      />
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        ) : (
          <div className="flex items-center gap-2 rounded-lg bg-emerald-50/60 p-3 text-xs text-emerald-800">
            <Shield className="h-4 w-4 text-emerald-600 shrink-0" />
            <span>No suspicious cross-dispute velocity spikes or syndicate anomalies detected for this case.</span>
          </div>
        )}

        {/* Related Disputes Table */}
        {hasRelated && (
          <div className="space-y-3 pt-2">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Linked Dispute Cases ({data.dispute_summaries.length})
            </h4>
            <div className="overflow-x-auto rounded-xl border border-slate-200">
              <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
                <thead className="bg-slate-50 text-[11px] font-semibold text-slate-600">
                  <tr>
                    <th className="px-3.5 py-2.5">Dispute ID</th>
                    <th className="px-3.5 py-2.5">Title</th>
                    <th className="px-3.5 py-2.5">Customer / Merchant</th>
                    <th className="px-3.5 py-2.5">Dispute Type</th>
                    <th className="px-3.5 py-2.5">Claimed</th>
                    <th className="px-3.5 py-2.5">Opened</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 bg-white">
                  {data.dispute_summaries.map((rel) => (
                    <tr
                      key={rel.dispute_id}
                      className="transition hover:bg-slate-50/80"
                    >
                      <td className="whitespace-nowrap px-3.5 py-2.5">
                        {onSelectDispute ? (
                          <button
                            type="button"
                            onClick={() => onSelectDispute(rel.dispute_id)}
                            className="inline-flex items-center gap-1 font-mono font-bold text-indigo-600 hover:text-indigo-800"
                          >
                            {rel.dispute_id}
                            <ArrowUpRight className="h-3 w-3" />
                          </button>
                        ) : (
                          <span className="font-mono font-bold text-slate-800">{rel.dispute_id}</span>
                        )}
                      </td>
                      <td className="px-3.5 py-2.5 text-slate-800 font-medium max-w-xs truncate">
                        {rel.title}
                      </td>
                      <td className="whitespace-nowrap px-3.5 py-2.5 text-slate-700">
                        <div className="font-medium">{rel.customer_name}</div>
                        <div className="text-[10px] text-slate-400">{rel.merchant_name}</div>
                      </td>
                      <td className="whitespace-nowrap px-3.5 py-2.5 text-slate-600">
                        {labelDisputeType(rel.dispute_type)}
                      </td>
                      <td className="whitespace-nowrap px-3.5 py-2.5 font-mono text-slate-900">
                        {formatCurrency(rel.claimed_amount)}
                      </td>
                      <td className="whitespace-nowrap px-3.5 py-2.5 font-mono text-slate-500 text-[11px]">
                        {formatDateTime(rel.opened_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </Card>
  )
}
