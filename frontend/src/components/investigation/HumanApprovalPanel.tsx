import { useState } from 'react'
import { CheckCircle2, Lock, ShieldAlert, UserCheck } from 'lucide-react'
import type {
  DisputeRecord,
  HumanDecisionType,
  InvestigationRun,
  RecommendationAction,
} from '../../types'
import { cn, formatCurrency, formatDateTime, labelRecommendation } from '../../lib/format'
import { Card, RecommendationBadge, SectionHeader } from '../ui/Primitives'

interface HumanApprovalPanelProps {
  dispute: DisputeRecord
  investigation: InvestigationRun
  submitting: boolean
  onApprove: (payload: {
    decision: HumanDecisionType
    final_action?: RecommendationAction
    final_amount?: number
    reviewer_name: string
    reviewer_role: string
    note: string
  }) => Promise<void>
}

const ACTION_OPTIONS: RecommendationAction[] = [
  'APPROVE_REFUND',
  'PARTIAL_REFUND',
  'REJECT_CLAIM',
  'REQUEST_MORE_EVIDENCE',
  'ESCALATE_FRAUD_REVIEW',
]

export function HumanApprovalPanel({
  dispute,
  investigation,
  submitting,
  onApprove,
}: HumanApprovalPanelProps) {
  const [decision, setDecision] = useState<HumanDecisionType>('APPROVE_RECOMMENDATION')
  const [overrideAction, setOverrideAction] = useState<RecommendationAction>(investigation.recommendation)
  const [overrideAmount, setOverrideAmount] = useState<string>(String(investigation.recommended_amount))
  const [reviewerName, setReviewerName] = useState('Alex Rivera')
  const [note, setNote] = useState('')
  const [error, setError] = useState('')

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (note.trim().length < 5) {
      setError('Please enter an approval rationale (at least 5 characters) for the audit trail.')
      return
    }
    setError('')
    try {
      await onApprove({
        decision,
        final_action: decision === 'OVERRIDE_DECISION' ? overrideAction : undefined,
        final_amount:
          decision === 'OVERRIDE_DECISION' ? Number(overrideAmount || 0) : undefined,
        reviewer_name: reviewerName.trim() || 'Alex Rivera',
        reviewer_role: 'Senior Trust & Safety Analyst',
        note: note.trim(),
      })
      setNote('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to record approval')
    }
  }

  return (
    <Card className="overflow-hidden border-indigo-200/80">
      <SectionHeader
        icon={<UserCheck className="h-4 w-4 text-indigo-600" />}
        title="Human-in-the-Loop Approval Gate"
        subtitle="AI recommendations are never auto-finalized. Explicit analyst sign-off is logged immutably."
        action={
          dispute.final_decision ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700 ring-1 ring-emerald-200">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Finalized by Human
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700 ring-1 ring-indigo-200">
              <Lock className="h-3.5 w-3.5" />
              Approval Required
            </span>
          )
        }
      />

      <div className="space-y-4 p-5">
        {dispute.final_decision && (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                <span className="text-xs font-semibold text-emerald-900">
                  Signed off by {dispute.final_decision.reviewer_name} ({dispute.final_decision.reviewer_role})
                </span>
              </div>
              <span className="font-mono text-[11px] text-emerald-700">
                {formatDateTime(dispute.final_decision.decided_at)} • v{dispute.final_decision.investigation_version}
              </span>
            </div>
            <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-emerald-900">
              <RecommendationBadge action={dispute.final_decision.final_action} />
              <span className="font-mono font-bold">
                Final Payout: {formatCurrency(dispute.final_decision.final_amount)}
              </span>
            </div>
            <p className="mt-2 text-xs italic text-emerald-800">
              "{dispute.final_decision.note}"
            </p>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-2 gap-2">
            {(
              [
                { id: 'APPROVE_RECOMMENDATION', label: 'Approve Agent Rec', desc: `${labelRecommendation(investigation.recommendation)} (${formatCurrency(investigation.recommended_amount)})` },
                { id: 'OVERRIDE_DECISION', label: 'Override Decision', desc: 'Set custom action & payout' },
                { id: 'REQUEST_MORE_INFO', label: 'Request More Info', desc: 'Hold payout pending docs' },
                { id: 'ESCALATE', label: 'Escalate Fraud Team', desc: 'Lock & route to specialist' },
              ] as const
            ).map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => setDecision(opt.id)}
                className={cn(
                  'rounded-lg border p-3 text-left transition',
                  decision === opt.id
                    ? 'border-indigo-500 bg-indigo-50/70 ring-1 ring-indigo-500'
                    : 'border-slate-200 bg-white hover:border-slate-300',
                )}
              >
                <div className="text-xs font-semibold text-slate-900">{opt.label}</div>
                <div className="mt-0.5 text-[11px] text-slate-500">{opt.desc}</div>
              </button>
            ))}
          </div>

          {decision === 'OVERRIDE_DECISION' && (
            <div className="grid gap-3 rounded-lg border border-amber-200 bg-amber-50/50 p-3 sm:grid-cols-2">
              <label className="block">
                <span className="text-[11px] font-semibold uppercase tracking-wide text-amber-800">
                  Override Action
                </span>
                <select
                  value={overrideAction}
                  onChange={(e) => setOverrideAction(e.target.value as RecommendationAction)}
                  className="mt-1 w-full rounded-md border border-amber-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-900"
                >
                  {ACTION_OPTIONS.map((a) => (
                    <option key={a} value={a}>
                      {labelRecommendation(a)}
                    </option>
                  ))}
                </select>
              </label>
              <label className="block">
                <span className="text-[11px] font-semibold uppercase tracking-wide text-amber-800">
                  Override Payout ($)
                </span>
                <input
                  type="number"
                  step="0.01"
                  min="0"
                  value={overrideAmount}
                  onChange={(e) => setOverrideAmount(e.target.value)}
                  className="mt-1 w-full rounded-md border border-amber-300 bg-white px-2.5 py-1.5 font-mono text-xs text-slate-900"
                />
              </label>
            </div>
          )}

          <div className="grid gap-3 sm:grid-cols-3">
            <label className="block sm:col-span-1">
              <span className="text-xs font-medium text-slate-700">Reviewer</span>
              <input
                type="text"
                value={reviewerName}
                onChange={(e) => setReviewerName(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
            </label>
            <label className="block sm:col-span-2">
              <span className="text-xs font-medium text-slate-700">Decision Rationale (Audit Logged)</span>
              <input
                type="text"
                value={note}
                onChange={(e) => setNote(e.target.value)}
                placeholder="e.g., Confirmed independent proof matches gateway mismatch…"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-xs focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
            </label>
          </div>

          {error && (
            <p className="flex items-center gap-1.5 text-xs font-medium text-rose-600">
              <ShieldAlert className="h-3.5 w-3.5" />
              {error}
            </p>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-slate-900 px-4 py-2.5 text-xs font-semibold text-white shadow-sm transition hover:bg-slate-800 disabled:opacity-50"
          >
            <UserCheck className="h-4 w-4 text-emerald-400" />
            {submitting
              ? 'Recording Human Decision…'
              : dispute.final_decision
              ? 'Record Updated Human Decision'
              : 'Sign Off & Record Human Decision'}
          </button>
        </form>
      </div>
    </Card>
  )
}
