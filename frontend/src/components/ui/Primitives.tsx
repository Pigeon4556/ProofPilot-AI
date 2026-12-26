import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  HelpCircle,
  ShieldAlert,
  XCircle,
} from 'lucide-react'
import type {
  DisputeStatus,
  RecommendationAction,
  Severity,
} from '../../types'
import {
  cn,
  labelRecommendation,
  labelStatus,
  severityClasses,
} from '../../lib/format'

export function StatusBadge({ status }: { status: DisputeStatus }) {
  const styles: Record<DisputeStatus, { cls: string; icon: typeof Clock }> = {
    OPEN: { cls: 'bg-slate-100 text-slate-700 ring-slate-200', icon: Clock },
    PENDING_APPROVAL: { cls: 'bg-indigo-50 text-indigo-700 ring-indigo-200', icon: Clock },
    APPROVED: { cls: 'bg-emerald-50 text-emerald-700 ring-emerald-200', icon: CheckCircle2 },
    REJECTED: { cls: 'bg-slate-100 text-slate-700 ring-slate-300', icon: XCircle },
    ESCALATED: { cls: 'bg-rose-50 text-rose-700 ring-rose-200', icon: ShieldAlert },
    NEEDS_INFO: { cls: 'bg-amber-50 text-amber-700 ring-amber-200', icon: HelpCircle },
  }
  const { cls, icon: Icon } = styles[status]
  return (
    <span className={cn('inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset whitespace-nowrap', cls)}>
      <Icon className="h-3.5 w-3.5" />
      {labelStatus(status)}
    </span>
  )
}

export function RecommendationBadge({ action }: { action?: RecommendationAction | null }) {
  if (!action) {
    return <span className="text-xs text-slate-400">Pending</span>
  }
  const styles: Record<RecommendationAction, string> = {
    APPROVE_REFUND: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
    PARTIAL_REFUND: 'bg-sky-50 text-sky-700 ring-sky-200',
    REJECT_CLAIM: 'bg-slate-100 text-slate-700 ring-slate-300',
    REQUEST_MORE_EVIDENCE: 'bg-amber-50 text-amber-700 ring-amber-200',
    ESCALATE_FRAUD_REVIEW: 'bg-rose-50 text-rose-700 ring-rose-200',
  }
  return (
    <span className={cn('inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-semibold ring-1 ring-inset whitespace-nowrap', styles[action])}>
      {action === 'ESCALATE_FRAUD_REVIEW' && <AlertTriangle className="h-3 w-3" />}
      {labelRecommendation(action)}
    </span>
  )
}

export function SeverityBadge({ severity }: { severity: Severity }) {
  return (
    <span className={cn('inline-flex items-center rounded-md px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide whitespace-nowrap', severityClasses(severity))}>
      {severity}
    </span>
  )
}

export function PriorityPill({ priority }: { priority: 'LOW' | 'MEDIUM' | 'HIGH' | 'URGENT' }) {
  const map = {
    URGENT: 'bg-rose-600 text-white',
    HIGH: 'bg-orange-100 text-orange-800',
    MEDIUM: 'bg-sky-100 text-sky-800',
    LOW: 'bg-slate-100 text-slate-600',
  }
  return (
    <span className={cn('inline-flex items-center rounded px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wider', map[priority])}>
      {priority}
    </span>
  )
}

export function ConfidenceBar({
  score,
  compact = false,
}: {
  score: number
  compact?: boolean
}) {
  const color =
    score >= 80
      ? 'bg-emerald-500'
      : score >= 60
      ? 'bg-amber-500'
      : 'bg-rose-500'

  const textColor =
    score >= 80
      ? 'text-emerald-700'
      : score >= 60
      ? 'text-amber-700'
      : 'text-rose-700'

  return (
    <div className={cn('flex items-center gap-2', compact ? 'min-w-[96px]' : 'w-full')}>
      <div className={cn('flex-1 overflow-hidden rounded-full bg-slate-200', compact ? 'h-1.5' : 'h-2.5')}>
        <div
          className={cn('h-full rounded-full transition-all duration-500', color)}
          style={{ width: `${Math.max(4, Math.min(100, score))}%` }}
        />
      </div>
      <span className={cn('font-mono text-xs font-semibold tabular-nums', textColor)}>
        {score}%
      </span>
    </div>
  )
}

export function Card({
  children,
  className,
}: {
  children: React.ReactNode
  className?: string
}) {
  return (
    <div className={cn('rounded-xl border border-slate-200/80 bg-white shadow-card', className)}>
      {children}
    </div>
  )
}

export function SectionHeader({
  title,
  subtitle,
  action,
  icon,
}: {
  title: string
  subtitle?: string
  action?: React.ReactNode
  icon?: React.ReactNode
}) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 px-5 py-4">
      <div className="flex items-start gap-2.5">
        {icon && <div className="mt-0.5 text-slate-500">{icon}</div>}
        <div>
          <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
          {subtitle && <p className="mt-0.5 text-xs text-slate-500">{subtitle}</p>}
        </div>
      </div>
      {action}
    </div>
  )
}
