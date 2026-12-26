import { ArrowRight, GitCompareArrows, TrendingDown, TrendingUp } from 'lucide-react'
import type { InvestigationDiff } from '../../types'
import { cn, formatCurrency } from '../../lib/format'
import { RecommendationBadge } from '../ui/Primitives'

export function ReassessmentDiffBanner({ diff }: { diff: InvestigationDiff }) {
  const positive = diff.confidence_delta >= 0

  return (
    <div className="rounded-xl border border-indigo-200 bg-gradient-to-r from-indigo-50/90 via-white to-emerald-50/60 p-5 shadow-card">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-sm">
            <GitCompareArrows className="h-4 w-4" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h4 className="text-sm font-semibold text-slate-900">
                Agent Reassessment Diff — v{diff.previous_version} → v{diff.new_version}
              </h4>
              {diff.recommendation_changed && (
                <span className="rounded-full bg-indigo-600 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-white">
                  Decision Changed
                </span>
              )}
            </div>
            <p className="text-xs text-slate-600">
              Triggered by: <span className="font-medium text-slate-800">{diff.triggered_by}</span>
            </p>
          </div>
        </div>

        <div
          className={cn(
            'inline-flex items-center gap-1 rounded-full px-3 py-1 font-mono text-xs font-bold',
            positive
              ? 'bg-emerald-100 text-emerald-800'
              : 'bg-rose-100 text-rose-800',
          )}
        >
          {positive ? <TrendingUp className="h-3.5 w-3.5" /> : <TrendingDown className="h-3.5 w-3.5" />}
          {diff.confidence_delta >= 0 ? '+' : ''}
          {diff.confidence_delta} pts confidence
        </div>
      </div>

      {/* Comparison strip */}
      <div className="mt-4 grid gap-3 sm:grid-cols-3">
        <div className="rounded-lg border border-slate-200/80 bg-white px-3.5 py-2.5">
          <p className="text-[11px] font-medium uppercase tracking-wide text-slate-400">
            Recommendation
          </p>
          <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
            <RecommendationBadge action={diff.previous_recommendation} />
            <ArrowRight className="h-3.5 w-3.5 text-slate-400" />
            <RecommendationBadge action={diff.new_recommendation} />
          </div>
        </div>

        <div className="rounded-lg border border-slate-200/80 bg-white px-3.5 py-2.5">
          <p className="text-[11px] font-medium uppercase tracking-wide text-slate-400">
            Confidence Score
          </p>
          <div className="mt-1.5 flex items-center gap-2 font-mono text-sm font-bold">
            <span className="text-slate-500">{diff.previous_confidence}%</span>
            <ArrowRight className="h-3.5 w-3.5 text-slate-400" />
            <span className={positive ? 'text-emerald-700' : 'text-rose-700'}>
              {diff.new_confidence}%
            </span>
          </div>
        </div>

        <div className="rounded-lg border border-slate-200/80 bg-white px-3.5 py-2.5">
          <p className="text-[11px] font-medium uppercase tracking-wide text-slate-400">
            Recommended Payout
          </p>
          <div className="mt-1.5 flex items-center gap-2 font-mono text-sm font-bold">
            <span className="text-slate-500">{formatCurrency(diff.previous_amount)}</span>
            <ArrowRight className="h-3.5 w-3.5 text-slate-400" />
            <span className="text-slate-900">{formatCurrency(diff.new_amount)}</span>
          </div>
        </div>
      </div>

      {(diff.new_conflicts.length > 0 || diff.resolved_conflicts.length > 0 || diff.new_patterns.length > 0) && (
        <div className="mt-3 flex flex-wrap gap-2 text-[11px]">
          {diff.resolved_conflicts.map((c) => (
            <span key={c} className="rounded-md bg-emerald-50 px-2 py-1 font-medium text-emerald-700 ring-1 ring-emerald-200">
              Resolved: {c}
            </span>
          ))}
          {diff.new_conflicts.map((c) => (
            <span key={c} className="rounded-md bg-rose-50 px-2 py-1 font-medium text-rose-700 ring-1 ring-rose-200">
              New Conflict: {c}
            </span>
          ))}
          {diff.new_patterns.map((p) => (
            <span key={p} className="rounded-md bg-orange-50 px-2 py-1 font-medium text-orange-700 ring-1 ring-orange-200">
              New Signal: {p}
            </span>
          ))}
        </div>
      )}
    </div>
  )
}
