import { AlertTriangle, CheckCircle2, MinusCircle, Receipt, Tag, XCircle } from 'lucide-react'
import type { PromoVerificationResult, ReceiptRecord, SourceCitation, TransactionRecord } from '../../types'
import { cn, formatCurrency } from '../../lib/format'
import { Card, SectionHeader } from '../ui/Primitives'
import { CitationChips } from './CitationChips'

interface PromoVerificationPanelProps {
  receipt: ReceiptRecord
  transaction: TransactionRecord
  verification: PromoVerificationResult
  onInspectCitation?: (citation: SourceCitation) => void
}

export function PromoVerificationPanel({
  receipt,
  transaction,
  verification,
  onInspectCitation,
}: PromoVerificationPanelProps) {
  const billMismatch = Math.abs(transaction.settled_total - receipt.canonical_total) > 0.01
  const uploadMismatch =
    receipt.customer_submitted_total !== undefined &&
    receipt.customer_submitted_total !== null &&
    Math.abs(receipt.customer_submitted_total - receipt.canonical_total) > 0.01

  return (
    <Card className="overflow-hidden">
      <SectionHeader
        icon={<Tag className="h-4 w-4 text-indigo-600" />}
        title="Bill vs. Promotional Offer Verification"
        subtitle="Line-item receipt reconciliation against payment ledger and promotional policy rules."
        action={
          verification.promo_found ? (
            <span
              className={cn(
                'inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 font-mono text-xs font-semibold',
                verification.is_eligible
                  ? 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200'
                  : 'bg-rose-50 text-rose-700 ring-1 ring-rose-200',
              )}
            >
              {verification.promo_code} • {verification.is_eligible ? 'ELIGIBLE' : 'RULE VIOLATION'}
            </span>
          ) : (
            <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600">
              No Promo Code
            </span>
          )
        }
      />

      <div className="grid gap-5 p-5 xl:grid-cols-12">
        {/* Left: Itemized Receipt & Ledger Reconciliation */}
        <div className="space-y-3 xl:col-span-5">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
            <Receipt className="h-3.5 w-3.5" />
            Itemized Bill ({receipt.receipt_id})
          </div>
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <div className="divide-y divide-slate-200/80">
              {receipt.line_items.map((item) => (
                <div key={item.sku} className="flex items-start justify-between gap-3 py-2 first:pt-0">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-medium text-slate-900">{item.name}</span>
                      {item.returned && (
                        <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-amber-800">
                          Returned
                        </span>
                      )}
                    </div>
                    <p className="font-mono text-[10px] text-slate-500">
                      {item.sku} • {item.category} • Qty {item.quantity}
                    </p>
                  </div>
                  <span className="font-mono text-xs font-semibold text-slate-800">
                    {formatCurrency(item.unit_price * item.quantity)}
                  </span>
                </div>
              ))}
            </div>

            <div className="mt-3 space-y-1.5 border-t border-slate-200 pt-3 text-xs">
              <div className="flex justify-between text-slate-600">
                <span>Subtotal</span>
                <span className="font-mono">{formatCurrency(receipt.subtotal)}</span>
              </div>
              {receipt.promo_discount_shown > 0 && (
                <div className="flex justify-between text-emerald-700">
                  <span>Promo Shown ({receipt.promo_code_shown})</span>
                  <span className="font-mono">-{formatCurrency(receipt.promo_discount_shown)}</span>
                </div>
              )}
              {receipt.tax > 0 && (
                <div className="flex justify-between text-slate-600">
                  <span>Tax</span>
                  <span className="font-mono">{formatCurrency(receipt.tax)}</span>
                </div>
              )}
              {receipt.shipping > 0 && (
                <div className="flex justify-between text-slate-600">
                  <span>Shipping</span>
                  <span className="font-mono">{formatCurrency(receipt.shipping)}</span>
                </div>
              )}
              <div className="flex justify-between border-t border-slate-200 pt-2 font-semibold text-slate-900">
                <span>Canonical Receipt Total</span>
                <span className="font-mono">{formatCurrency(receipt.canonical_total)}</span>
              </div>
              <div
                className={cn(
                  'flex justify-between rounded-md px-2 py-1 font-semibold',
                  billMismatch ? 'bg-rose-50 text-rose-700' : 'bg-emerald-50/70 text-emerald-800',
                )}
              >
                <span>Payment Ledger Settled</span>
                <span className="font-mono">{formatCurrency(transaction.settled_total)}</span>
              </div>
              {transaction.pending_auth_total > 0 && (
                <div className="flex justify-between rounded-md bg-amber-50 px-2 py-1 text-amber-800">
                  <span>Pending Auth Hold (Unsettled)</span>
                  <span className="font-mono">{formatCurrency(transaction.pending_auth_total)}</span>
                </div>
              )}
              {uploadMismatch && receipt.customer_submitted_total != null && (
                <div className="flex justify-between rounded-md bg-rose-100 px-2 py-1 font-bold text-rose-800">
                  <span>Customer Uploaded PDF Total</span>
                  <span className="font-mono">{formatCurrency(receipt.customer_submitted_total)}</span>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Right: Rule-by-rule promo checks */}
        <div className="space-y-3 xl:col-span-7">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Promotional Rule Checklist
            </span>
            {verification.clawback_amount > 0 && (
              <span className="rounded-md bg-amber-100 px-2 py-0.5 font-mono text-[11px] font-bold text-amber-800">
                Clawback: -{formatCurrency(verification.clawback_amount)}
              </span>
            )}
          </div>

          <div className="space-y-2">
            {verification.rule_checks.map((rule) => {
              const Icon =
                rule.status === 'PASS'
                  ? CheckCircle2
                  : rule.status === 'FAIL'
                  ? XCircle
                  : rule.status === 'WARNING'
                  ? AlertTriangle
                  : MinusCircle
              const styles =
                rule.status === 'PASS'
                  ? 'border-emerald-200/80 bg-emerald-50/40 text-emerald-700'
                  : rule.status === 'FAIL'
                  ? 'border-rose-200 bg-rose-50/60 text-rose-700'
                  : rule.status === 'WARNING'
                  ? 'border-amber-200 bg-amber-50/60 text-amber-700'
                  : 'border-slate-200 bg-slate-50 text-slate-500'
              return (
                <div
                  key={rule.rule_id}
                  className={cn('flex items-start gap-3 rounded-lg border px-3.5 py-2.5', styles)}
                >
                  <Icon className="mt-0.5 h-4 w-4 shrink-0" />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-slate-900">{rule.label}</span>
                      <span className="font-mono text-[10px] font-bold uppercase">{rule.status}</span>
                    </div>
                    <p className="mt-0.5 text-xs text-slate-700">{rule.detail}</p>
                    <div className="mt-1 flex flex-wrap gap-3 font-mono text-[10px] text-slate-500">
                      <span>Expected: {rule.expected}</span>
                      <span>•</span>
                      <span>Actual: {rule.actual}</span>
                    </div>
                    <CitationChips citations={rule.citations} onInspectCitation={onInspectCitation} compact />
                  </div>
                </div>
              )
            })}
          </div>

          {verification.math_explanation && (
            <div className="rounded-lg border border-indigo-200/80 bg-indigo-50/50 px-3.5 py-2.5 text-xs text-indigo-900">
              <span className="font-semibold">Calculated Math: </span>
              {verification.math_explanation}
            </div>
          )}
        </div>
      </div>
    </Card>
  )
}
