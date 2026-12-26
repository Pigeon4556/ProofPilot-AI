import {
  Activity,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  DollarSign,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  TrendingUp,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { DashboardSummaryResponse } from '../types'
import {
  cn,
  formatCurrency,
  formatDateTime,
  labelDisputeType,
  labelRecommendation,
} from '../lib/format'
import {
  Card,
  ConfidenceBar,
  PriorityPill,
  RecommendationBadge,
  SectionHeader,
  StatusBadge,
} from '../components/ui/Primitives'

interface DashboardPageProps {
  data: DashboardSummaryResponse
  onSelectDispute: (id: string) => void
  onOpenQueue: () => void
}

const PIE_COLORS: Record<string, string> = {
  APPROVE_REFUND: '#10b981',
  PARTIAL_REFUND: '#0ea5e9',
  REJECT_CLAIM: '#64748b',
  REQUEST_MORE_EVIDENCE: '#f59e0b',
  ESCALATE_FRAUD_REVIEW: '#e11d48',
}

export function DashboardPage({ data, onSelectDispute, onOpenQueue }: DashboardPageProps) {
  const { kpis } = data

  const kpiCards = [
    {
      label: 'Awaiting Human Approval',
      value: kpis.pending_approval,
      hint: `of ${kpis.total_disputes} active cases`,
      icon: Clock,
      tone: 'indigo',
    },
    {
      label: 'Avg. Confidence Score',
      value: `${kpis.avg_confidence}%`,
      hint: `${kpis.independent_sources} independent sources`,
      icon: TrendingUp,
      tone: 'emerald',
    },
    {
      label: 'Conflicts & Fraud Signals',
      value: `${kpis.total_conflicts} / ${kpis.suspicious_signals}`,
      hint: 'cross-source contradictions / anomalies',
      icon: ShieldAlert,
      tone: 'rose',
    },
    {
      label: 'Prevented Exposure',
      value: formatCurrency(kpis.prevented_exposure),
      hint: `vs. ${formatCurrency(kpis.total_claimed_amount)} claimed`,
      icon: DollarSign,
      tone: 'slate',
    },
  ]

  const pieData = data.recommendation_breakdown.map((item) => ({
    ...item,
    label: labelRecommendation(item.name as never),
    color: PIE_COLORS[item.name] ?? '#6366f1',
  }))

  return (
    <div className="space-y-6">
      {/* Hero Banner */}
      <div className="relative overflow-hidden rounded-2xl bg-slate-950 px-6 py-6 text-white shadow-elevated">
        <div className="pointer-events-none absolute -right-16 -top-16 h-64 w-64 rounded-full bg-indigo-500/20 blur-3xl" />
        <div className="pointer-events-none absolute bottom-0 right-40 h-40 w-40 rounded-full bg-emerald-500/15 blur-2xl" />
        <div className="relative flex flex-wrap items-center justify-between gap-4">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-2.5 py-0.5 text-[11px] font-medium text-emerald-300 ring-1 ring-white/15">
              <Sparkles className="h-3 w-3" />
              Trust & Safety AI Agent • Local Investigation Workspace
            </div>
            <h1 className="mt-3 text-2xl font-bold tracking-tight sm:text-3xl">
              ProofPilot AI Command Center
            </h1>
            <p className="mt-1.5 text-sm text-slate-300">
              <span className="font-semibold text-white">Every Claim Deserves Proof.</span>{' '}
              Cross-verify bills, promotional rules, payment ledgers, and fulfillment logs—then reconsider recommendations when new evidence arrives.
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5">
            <button
              onClick={() => onSelectDispute('DSP-1003')}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-xs font-semibold text-white shadow-lg shadow-indigo-600/25 transition hover:bg-indigo-500"
            >
              Try Live Reassessment Demo
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
            <button
              onClick={onOpenQueue}
              className="inline-flex items-center gap-2 rounded-lg bg-white/10 px-4 py-2.5 text-xs font-semibold text-white ring-1 ring-white/20 transition hover:bg-white/15"
            >
              View All Disputes
            </button>
          </div>
        </div>
      </div>

      {/* KPI Row */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kpiCards.map((card) => {
          const Icon = card.icon
          const iconBg = {
            indigo: 'bg-indigo-50 text-indigo-600',
            emerald: 'bg-emerald-50 text-emerald-600',
            rose: 'bg-rose-50 text-rose-600',
            slate: 'bg-slate-100 text-slate-700',
          }[card.tone]
          return (
            <Card key={card.label} className="p-5">
              <div className="flex items-start justify-between">
                <div>
                  <p className="text-xs font-medium text-slate-500">{card.label}</p>
                  <p className="mt-2 font-mono text-2xl font-bold tracking-tight text-slate-900">
                    {card.value}
                  </p>
                  <p className="mt-1 text-[11px] text-slate-500">{card.hint}</p>
                </div>
                <div className={cn('flex h-10 w-10 items-center justify-center rounded-xl', iconBg)}>
                  <Icon className="h-5 w-5" />
                </div>
              </div>
            </Card>
          )
        })}
      </div>

      {/* Charts Row */}
      <div className="grid gap-5 lg:grid-cols-12">
        <Card className="lg:col-span-5">
          <SectionHeader
            icon={<ShieldCheck className="h-4 w-4 text-indigo-600" />}
            title="AI Recommendations Mix"
            subtitle="Distribution of current evidence-backed decisions"
          />
          <div className="flex flex-col items-center gap-4 p-5 sm:flex-row">
            <div className="h-52 w-52 shrink-0">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={pieData}
                    dataKey="value"
                    nameKey="label"
                    innerRadius={52}
                    outerRadius={80}
                    paddingAngle={3}
                  >
                    {pieData.map((entry) => (
                      <Cell key={entry.name} fill={entry.color} />
                    ))}
                  </Pie>
                  <Tooltip
                    contentStyle={{
                      borderRadius: 10,
                      border: '1px solid #e2e8f0',
                      fontSize: 12,
                    }}
                  />
                </PieChart>
              </ResponsiveContainer>
            </div>
            <div className="w-full space-y-2.5">
              {pieData.map((item) => (
                <div key={item.name} className="flex items-center justify-between text-xs">
                  <div className="flex items-center gap-2">
                    <span
                      className="h-2.5 w-2.5 rounded-full"
                      style={{ backgroundColor: item.color }}
                    />
                    <span className="font-medium text-slate-700">{item.label}</span>
                  </div>
                  <span className="font-mono font-bold text-slate-900">{item.value}</span>
                </div>
              ))}
            </div>
          </div>
        </Card>

        <Card className="lg:col-span-7">
          <SectionHeader
            icon={<TrendingUp className="h-4 w-4 text-emerald-600" />}
            title="Confidence Score Distribution"
            subtitle="Higher confidence indicates stronger multi-source agreement; low confidence invites more evidence"
          />
          <div className="h-60 p-5">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.confidence_distribution} barSize={46}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                <XAxis
                  dataKey="bucket"
                  tick={{ fontSize: 12, fill: '#475569' }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  allowDecimals={false}
                  tick={{ fontSize: 12, fill: '#64748b' }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  cursor={{ fill: '#f8fafc' }}
                  contentStyle={{
                    borderRadius: 10,
                    border: '1px solid #e2e8f0',
                    fontSize: 12,
                  }}
                />
                <Bar dataKey="count" radius={[8, 8, 0, 0]}>
                  {data.confidence_distribution.map((entry, i) => (
                    <Cell
                      key={entry.bucket}
                      fill={i === 0 ? '#f59e0b' : i === 1 ? '#6366f1' : '#10b981'}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Priority Queue & Recent Activity */}
      <div className="grid gap-5 xl:grid-cols-12">
        <Card className="overflow-hidden xl:col-span-8">
          <SectionHeader
            icon={<AlertTriangle className="h-4 w-4 text-amber-600" />}
            title="Priority Investigation Queue"
            subtitle="Click any case to inspect multi-source proof, add evidence, or record human approval"
            action={
              <button
                onClick={onOpenQueue}
                className="text-xs font-semibold text-indigo-600 hover:text-indigo-700"
              >
                Open full queue →
              </button>
            }
          />
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50/70 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  <th className="px-5 py-3">Case</th>
                  <th className="px-3 py-3">Type</th>
                  <th className="px-3 py-3">Claimed</th>
                  <th className="px-3 py-3">Recommendation</th>
                  <th className="px-3 py-3">Confidence</th>
                  <th className="px-5 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.priority_queue.map((d) => (
                  <tr
                    key={d.dispute_id}
                    onClick={() => onSelectDispute(d.dispute_id)}
                    className="cursor-pointer transition hover:bg-indigo-50/40"
                  >
                    <td className="px-5 py-3.5">
                      <div className="flex items-center gap-2">
                        <span className="font-mono font-semibold text-indigo-700">
                          {d.dispute_id}
                        </span>
                        <PriorityPill priority={d.priority} />
                        {d.latest_version > 1 && (
                          <span className="rounded bg-emerald-100 px-1.5 py-0.5 font-mono text-[10px] font-bold text-emerald-800">
                            v{d.latest_version}
                          </span>
                        )}
                      </div>
                      <p className="mt-0.5 max-w-[260px] truncate font-medium text-slate-800">
                        {d.title}
                      </p>
                      <p className="text-[11px] text-slate-500">
                        {d.customer_name} • {d.merchant_name}
                      </p>
                    </td>
                    <td className="px-3 py-3.5 whitespace-nowrap text-slate-600">
                      {labelDisputeType(d.dispute_type)}
                    </td>
                    <td className="px-3 py-3.5 font-mono font-semibold text-slate-900">
                      {formatCurrency(d.claimed_amount)}
                    </td>
                    <td className="px-3 py-3.5">
                      <RecommendationBadge action={d.latest_recommendation} />
                    </td>
                    <td className="px-3 py-3.5">
                      <ConfidenceBar score={d.latest_confidence} compact />
                    </td>
                    <td className="px-5 py-3.5">
                      <StatusBadge status={d.status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>

        <Card className="overflow-hidden xl:col-span-4">
          <SectionHeader
            icon={<Activity className="h-4 w-4 text-indigo-600" />}
            title="Live Agent Activity"
            subtitle="Recent investigations, reassessments & sign-offs"
          />
          <div className="divide-y divide-slate-100 px-5">
            {data.recent_activity.slice(0, 7).map((entry) => {
              const dot =
                entry.event_type === 'HUMAN_APPROVAL'
                  ? 'bg-emerald-500'
                  : entry.event_type === 'REASSESSMENT_TRIGGERED'
                  ? 'bg-indigo-500'
                  : entry.event_type === 'EVIDENCE_ADDED'
                  ? 'bg-amber-500'
                  : 'bg-slate-400'
              return (
                <div
                  key={entry.audit_id}
                  onClick={() => entry.dispute_id && onSelectDispute(entry.dispute_id)}
                  className={cn(
                    'flex gap-3 py-3.5',
                    entry.dispute_id && 'cursor-pointer hover:opacity-80',
                  )}
                >
                  <div className="mt-1.5 flex flex-col items-center">
                    <span className={cn('h-2.5 w-2.5 rounded-full', dot)} />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-xs font-semibold text-slate-900">
                        {entry.title}
                      </span>
                    </div>
                    <p className="mt-0.5 line-clamp-2 text-[11px] text-slate-500">
                      {entry.detail}
                    </p>
                    <p className="mt-1 font-mono text-[10px] text-slate-400">
                      {formatDateTime(entry.timestamp)} • {entry.actor}
                    </p>
                  </div>
                </div>
              )
            })}
            {data.recent_activity.length === 0 && (
              <div className="flex flex-col items-center py-8 text-center text-xs text-slate-500">
                <CheckCircle2 className="h-6 w-6 text-slate-300" />
                <p className="mt-2">No activity yet.</p>
              </div>
            )}
          </div>
        </Card>
      </div>
    </div>
  )
}
