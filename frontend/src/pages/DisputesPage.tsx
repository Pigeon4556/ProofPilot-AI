import { useMemo, useState } from 'react'
import { AlertTriangle, ChevronRight, Search, ShieldAlert } from 'lucide-react'
import type { DisputeRecord, DisputeStatus, DisputeType } from '../types'
import { formatCurrency, labelDisputeType } from '../lib/format'
import {
  Card,
  ConfidenceBar,
  PriorityPill,
  RecommendationBadge,
  StatusBadge,
} from '../components/ui/Primitives'

interface DisputesPageProps {
  disputes: DisputeRecord[]
  onSelectDispute: (id: string) => void
}

export function DisputesPage({ disputes, onSelectDispute }: DisputesPageProps) {
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState<DisputeStatus | 'ALL'>('ALL')
  const [typeFilter, setTypeFilter] = useState<DisputeType | 'ALL'>('ALL')

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase()
    return disputes.filter((d) => {
      if (statusFilter !== 'ALL' && d.status !== statusFilter) return false
      if (typeFilter !== 'ALL' && d.dispute_type !== typeFilter) return false
      if (!q) return true
      return (
        d.dispute_id.toLowerCase().includes(q) ||
        d.title.toLowerCase().includes(q) ||
        d.customer_name.toLowerCase().includes(q) ||
        d.merchant_name.toLowerCase().includes(q) ||
        (d.claimed_promo_code ?? '').toLowerCase().includes(q)
      )
    })
  }, [disputes, search, statusFilter, typeFilter])

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900">Dispute Queue</h1>
          <p className="mt-0.5 text-sm text-slate-500">
            Search and filter active investigations. Every case requires explicit human sign-off.
          </p>
        </div>
        <span className="rounded-full bg-slate-200/70 px-3 py-1 font-mono text-xs font-semibold text-slate-700">
          {filtered.length} of {disputes.length} cases
        </span>
      </div>

      {/* Filters */}
      <Card className="p-4">
        <div className="grid gap-3 md:grid-cols-12">
          <div className="relative md:col-span-6">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search dispute ID, customer, merchant, or promo code…"
              className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
            />
          </div>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as DisputeStatus | 'ALL')}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700 md:col-span-3"
          >
            <option value="ALL">All Statuses</option>
            <option value="PENDING_APPROVAL">Awaiting Human Approval</option>
            <option value="APPROVED">Approved</option>
            <option value="REJECTED">Rejected</option>
            <option value="ESCALATED">Escalated</option>
            <option value="NEEDS_INFO">Needs Info</option>
          </select>
          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value as DisputeType | 'ALL')}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700 md:col-span-3"
          >
            <option value="ALL">All Dispute Types</option>
            <option value="PROMO_MISMATCH">Promo Mismatch</option>
            <option value="ITEM_NOT_RECEIVED">Item Not Received</option>
            <option value="DOUBLE_CHARGE">Double Charge</option>
            <option value="SUSPECTED_FRAUD">Suspected Fraud</option>
            <option value="PARTIAL_REFUND_MATH">Partial Return Math</option>
          </select>
        </div>
      </Card>

      {/* Queue Table */}
      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                <th className="px-5 py-3.5">Dispute Case</th>
                <th className="px-3 py-3.5">Type / Promo</th>
                <th className="px-3 py-3.5">Claimed / Rec</th>
                <th className="px-3 py-3.5">Signals</th>
                <th className="px-3 py-3.5">Recommendation</th>
                <th className="px-3 py-3.5">Confidence</th>
                <th className="px-3 py-3.5">Status</th>
                <th className="px-4 py-3.5" />
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.map((d) => (
                <tr
                  key={d.dispute_id}
                  onClick={() => onSelectDispute(d.dispute_id)}
                  className="cursor-pointer transition hover:bg-indigo-50/40"
                >
                  <td className="px-5 py-4">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono font-bold text-indigo-700">{d.dispute_id}</span>
                      <PriorityPill priority={d.priority} />
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-600">
                        v{d.latest_version}
                      </span>
                    </div>
                    <p className="mt-1 font-semibold text-slate-900">{d.title}</p>
                    <p className="mt-0.5 text-[11px] text-slate-500">
                      {d.customer_name} • {d.merchant_name} • Order {d.order_id}
                    </p>
                  </td>
                  <td className="px-3 py-4 whitespace-nowrap">
                    <div className="font-medium text-slate-700">
                      {labelDisputeType(d.dispute_type)}
                    </div>
                    {d.claimed_promo_code && (
                      <span className="mt-1 inline-block rounded bg-indigo-50 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-indigo-700">
                        {d.claimed_promo_code}
                      </span>
                    )}
                  </td>
                  <td className="px-3 py-4 whitespace-nowrap font-mono">
                    <div className="font-bold text-slate-900">{formatCurrency(d.claimed_amount)}</div>
                    <div className="text-[11px] text-emerald-700">
                      Rec: {formatCurrency(d.latest_recommended_amount)}
                    </div>
                  </td>
                  <td className="px-3 py-4 whitespace-nowrap">
                    <div className="flex flex-col gap-1">
                      <span className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-600">
                        <AlertTriangle className="h-3.5 w-3.5 text-amber-500" />
                        {d.conflict_count} conflict{d.conflict_count === 1 ? '' : 's'}
                      </span>
                      <span className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-600">
                        <ShieldAlert className="h-3.5 w-3.5 text-rose-500" />
                        {d.pattern_count} risk signal{d.pattern_count === 1 ? '' : 's'}
                      </span>
                    </div>
                  </td>
                  <td className="px-3 py-4">
                    <RecommendationBadge action={d.latest_recommendation} />
                  </td>
                  <td className="px-3 py-4">
                    <ConfidenceBar score={d.latest_confidence} compact />
                  </td>
                  <td className="px-3 py-4">
                    <StatusBadge status={d.status} />
                  </td>
                  <td className="px-4 py-4 text-right">
                    <ChevronRight className="inline h-4 w-4 text-slate-400" />
                  </td>
                </tr>
              ))}
              {filtered.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-5 py-12 text-center text-sm text-slate-500">
                    No disputes match the current search or filters.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
