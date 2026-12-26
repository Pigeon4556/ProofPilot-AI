import type {
  DisputeStatus,
  DisputeType,
  RecommendationAction,
  Severity,
} from '../types'

export function formatCurrency(amount: number, currency = 'USD'): string {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(amount)
}

export function formatDateTime(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(date)
}

export function formatShortDate(iso: string): string {
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  return new Intl.DateTimeFormat('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  }).format(date)
}

export function labelRecommendation(rec?: RecommendationAction | null): string {
  switch (rec) {
    case 'APPROVE_REFUND':
      return 'Approve Refund'
    case 'PARTIAL_REFUND':
      return 'Partial Refund'
    case 'REJECT_CLAIM':
      return 'Reject Claim'
    case 'REQUEST_MORE_EVIDENCE':
      return 'Request Evidence'
    case 'ESCALATE_FRAUD_REVIEW':
      return 'Escalate Fraud'
    default:
      return 'Pending'
  }
}

export function labelDisputeType(type: DisputeType): string {
  switch (type) {
    case 'PROMO_MISMATCH':
      return 'Promo Mismatch'
    case 'ITEM_NOT_RECEIVED':
      return 'Item Not Received'
    case 'DOUBLE_CHARGE':
      return 'Double Charge'
    case 'SUSPECTED_FRAUD':
      return 'Suspected Fraud'
    case 'PARTIAL_REFUND_MATH':
      return 'Partial Return Math'
  }
}

export function labelStatus(status: DisputeStatus): string {
  switch (status) {
    case 'OPEN':
      return 'Open'
    case 'PENDING_APPROVAL':
      return 'Awaiting Human Approval'
    case 'APPROVED':
      return 'Approved'
    case 'REJECTED':
      return 'Rejected'
    case 'ESCALATED':
      return 'Escalated'
    case 'NEEDS_INFO':
      return 'Needs Info'
  }
}

export function cn(...classes: (string | false | null | undefined)[]): string {
  return classes.filter(Boolean).join(' ')
}

export function severityClasses(severity: Severity): string {
  switch (severity) {
    case 'CRITICAL':
      return 'bg-rose-50 text-rose-700 ring-1 ring-rose-200'
    case 'HIGH':
      return 'bg-orange-50 text-orange-700 ring-1 ring-orange-200'
    case 'MEDIUM':
      return 'bg-amber-50 text-amber-700 ring-1 ring-amber-200'
    case 'LOW':
      return 'bg-slate-100 text-slate-700 ring-1 ring-slate-200'
  }
}
