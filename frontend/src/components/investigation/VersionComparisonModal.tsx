import { useState, useEffect } from 'react'
import {
  GitCompare,
  X,
  ArrowRight,
  TrendingUp,
  TrendingDown,
  AlertTriangle,
  FileCheck,
  Sparkles,
  Loader2,
  RefreshCw,
} from 'lucide-react'
import { api } from '../../api/client'
import type {
  InvestigationRun,
  SourceCitation,
  VersionComparisonResponse,
} from '../../types'
import { formatCurrency, formatDateTime, labelRecommendation, cn } from '../../lib/format'
import { CitationChips } from './CitationChips'

interface VersionComparisonModalProps {
  disputeId: string
  investigations: InvestigationRun[]
  initialV1?: number
  initialV2?: number
  onClose: () => void
  onInspectCitation?: (citation: SourceCitation) => void
}

export function VersionComparisonModal({
  disputeId,
  investigations,
  initialV1,
  initialV2,
  onClose,
  onInspectCitation,
}: VersionComparisonModalProps) {
  const availableVersions = investigations.map((i) => i.version).sort((a, b) => a - b)
  const defaultV1 = initialV1 ?? (availableVersions[0] || 1)
  const defaultV2 = initialV2 ?? (availableVersions[availableVersions.length - 1] || 1)

  const [v1, setV1] = useState<number>(defaultV1)
  const [v2, setV2] = useState<number>(defaultV2)
  const [comparison, setComparison] = useState<VersionComparisonResponse | null>(null)
  const [loading, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<string | null>(null)

  const fetchComparison = async () => {
    setLoading(true)
    setError(null)
    try {
      const resp = await api.compareVersions(disputeId, v1, v2)
      setComparison(resp)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to compare versions')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchComparison()
  }, [disputeId, v1, v2])

  const swapVersions = () => {
    setV1(v2)
    setV2(v1)
  }

  const getActionBadgeColor = (action: string) => {
    switch (action) {
      case 'APPROVE_REFUND':
        return 'bg-emerald-50 text-emerald-800 ring-emerald-300'
      case 'PARTIAL_REFUND':
        return 'bg-amber-50 text-amber-800 ring-amber-300'
      case 'REJECT_CLAIM':
        return 'bg-rose-50 text-rose-800 ring-rose-300'
      case 'ESCALATE_FRAUD_REVIEW':
        return 'bg-purple-50 text-purple-800 ring-purple-300'
      case 'REQUEST_MORE_EVIDENCE':
        return 'bg-sky-50 text-sky-800 ring-sky-300'
      default:
        return 'bg-slate-50 text-slate-800 ring-slate-300'
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4 backdrop-blur-xs overflow-y-auto">
      <div className="relative my-8 w-full max-w-4xl rounded-2xl bg-white shadow-2xl ring-1 ring-slate-200">
        {/* Modal Header */}
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-5">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600 ring-1 ring-inset ring-indigo-200">
              <GitCompare className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-lg font-bold text-slate-900">
                  Investigation Version Comparison
                </h2>
                <span className="font-mono text-xs font-semibold text-slate-500">
                  [{disputeId}]
                </span>
              </div>
              <p className="text-xs text-slate-500">
                Transparent differential between investigation runs, evidence shifts, and confidence trajectories.
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-700 transition"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Version Selector Bar */}
        <div className="flex flex-wrap items-center justify-between gap-4 bg-slate-50/80 px-6 py-3.5 border-b border-slate-200/80">
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-1.5">
              <span className="text-xs font-semibold text-slate-600">Baseline:</span>
              <select
                value={v1}
                onChange={(e) => setV1(Number(e.target.value))}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-bold text-slate-900 shadow-2xs focus:border-indigo-500 focus:outline-hidden"
              >
                {availableVersions.map((v) => (
                  <option key={`v1-${v}`} value={v}>
                    Version v{v}
                  </option>
                ))}
              </select>
            </div>

            <button
              type="button"
              onClick={swapVersions}
              title="Swap versions"
              className="rounded-md border border-slate-200 bg-white p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-900 transition shadow-2xs"
            >
              <RefreshCw className="h-3.5 w-3.5" />
            </button>

            <div className="flex items-center gap-1.5">
              <span className="text-xs font-semibold text-slate-600">Comparison:</span>
              <select
                value={v2}
                onChange={(e) => setV2(Number(e.target.value))}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-bold text-slate-900 shadow-2xs focus:border-indigo-500 focus:outline-hidden"
              >
                {availableVersions.map((v) => (
                  <option key={`v2-${v}`} value={v}>
                    Version v{v}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {comparison && (
            <div className="text-xs text-slate-500 font-medium">
              Comparing <strong className="text-slate-900">v{v1}</strong> ({formatDateTime(comparison.v1_created_at)}) → <strong className="text-slate-900">v{v2}</strong> ({formatDateTime(comparison.v2_created_at)})
            </div>
          )}
        </div>

        {/* Modal Body */}
        <div className="max-h-[70vh] overflow-y-auto p-6 space-y-6">
          {loading && (
            <div className="flex flex-col items-center justify-center py-16 text-slate-500">
              <Loader2 className="h-6 w-6 animate-spin text-indigo-600 mb-2" />
              <p className="text-xs font-medium">Computing version differentials...</p>
            </div>
          )}

          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-800">
              <strong className="font-semibold">Error:</strong> {error}
            </div>
          )}

          {!loading && comparison && (
            <>
              {/* Executive Summary Banner */}
              <div className="rounded-xl border border-indigo-100 bg-gradient-to-r from-indigo-50/70 to-slate-50 p-4">
                <div className="flex items-start gap-2.5">
                  <Sparkles className="h-4 w-4 text-indigo-600 shrink-0 mt-0.5" />
                  <div>
                    <h4 className="text-xs font-bold uppercase tracking-wider text-indigo-900">
                      Reassessment Differential Overview
                    </h4>
                    {comparison.reassessment_cause && (
                      <p className="mt-0.5 text-xs font-medium text-indigo-800">
                        Trigger: <strong className="font-bold">{comparison.reassessment_cause}</strong>
                      </p>
                    )}
                    <p className="mt-1.5 text-xs text-slate-700 leading-relaxed font-mono">
                      {comparison.summary}
                    </p>
                  </div>
                </div>
              </div>

              {/* 4 Metric Differential Cards */}
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
                {/* 1. Recommendation Action */}
                <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-3.5">
                  <span className="text-[11px] font-semibold text-slate-500">Recommendation</span>
                  <div className="mt-2 flex flex-col gap-1.5">
                    <span
                      className={cn(
                        'rounded-md px-2 py-0.5 text-[11px] font-bold ring-1 ring-inset w-fit',
                        getActionBadgeColor(comparison.v1_recommendation),
                      )}
                    >
                      v{v1}: {labelRecommendation(comparison.v1_recommendation)}
                    </span>
                    <div className="flex items-center gap-1.5">
                      <ArrowRight className="h-3.5 w-3.5 text-slate-400" />
                      <span
                        className={cn(
                          'rounded-md px-2 py-0.5 text-[11px] font-bold ring-1 ring-inset w-fit',
                          getActionBadgeColor(comparison.v2_recommendation),
                        )}
                      >
                        v{v2}: {labelRecommendation(comparison.v2_recommendation)}
                      </span>
                    </div>
                  </div>
                </div>

                {/* 2. Amount */}
                <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-3.5">
                  <span className="text-[11px] font-semibold text-slate-500">Refund Amount</span>
                  <div className="mt-1.5 flex items-baseline gap-1.5">
                    <span className="text-lg font-extrabold text-slate-900">
                      {formatCurrency(comparison.v2_amount)}
                    </span>
                    {comparison.amount_delta !== 0 ? (
                      <span
                        className={cn(
                          'text-xs font-bold',
                          comparison.amount_delta > 0 ? 'text-emerald-600' : 'text-rose-600',
                        )}
                      >
                        {comparison.amount_delta > 0 ? '+' : ''}
                        {formatCurrency(comparison.amount_delta)}
                      </span>
                    ) : (
                      <span className="text-xs font-medium text-slate-400">no change</span>
                    )}
                  </div>
                  <div className="text-[10px] text-slate-500 mt-0.5">
                    Baseline: {formatCurrency(comparison.v1_amount)}
                  </div>
                </div>

                {/* 3. Confidence Score */}
                <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-3.5">
                  <span className="text-[11px] font-semibold text-slate-500">Confidence Score</span>
                  <div className="mt-1.5 flex items-baseline gap-1.5">
                    <span className="text-lg font-extrabold text-slate-900">
                      {comparison.v2_confidence}%
                    </span>
                    {comparison.confidence_delta !== 0 ? (
                      <span
                        className={cn(
                          'flex items-center text-xs font-bold',
                          comparison.confidence_delta > 0 ? 'text-emerald-600' : 'text-rose-600',
                        )}
                      >
                        {comparison.confidence_delta > 0 ? (
                          <TrendingUp className="h-3 w-3 mr-0.5" />
                        ) : (
                          <TrendingDown className="h-3 w-3 mr-0.5" />
                        )}
                        {comparison.confidence_delta > 0 ? '+' : ''}
                        {comparison.confidence_delta}%
                      </span>
                    ) : (
                      <span className="text-xs font-medium text-slate-400">no change</span>
                    )}
                  </div>
                  <div className="text-[10px] text-slate-500 mt-0.5">
                    Baseline: {comparison.v1_confidence}% ({comparison.v1_confidence_label})
                  </div>
                </div>

                {/* 4. Risk Score */}
                <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-3.5">
                  <span className="text-[11px] font-semibold text-slate-500">Risk Score</span>
                  <div className="mt-1.5 flex items-baseline gap-1.5">
                    <span className="text-lg font-extrabold text-slate-900">
                      {comparison.v2_risk_score} pts
                    </span>
                    {comparison.risk_score_delta !== 0 ? (
                      <span
                        className={cn(
                          'text-xs font-bold',
                          comparison.risk_score_delta < 0 ? 'text-emerald-600' : 'text-rose-600',
                        )}
                      >
                        {comparison.risk_score_delta > 0 ? '+' : ''}
                        {comparison.risk_score_delta} pts
                      </span>
                    ) : (
                      <span className="text-xs font-medium text-slate-400">no change</span>
                    )}
                  </div>
                  <div className="text-[10px] text-slate-500 mt-0.5">
                    Baseline: {comparison.v1_risk_score} pts
                  </div>
                </div>
              </div>

              {/* Evidence Ingestion Differential */}
              <div className="rounded-xl border border-slate-200 p-4">
                <div className="flex items-center gap-2 mb-3">
                  <FileCheck className="h-4 w-4 text-emerald-600" />
                  <h4 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                    Evidence Ingestion & Artifacts Diff
                  </h4>
                </div>

                {comparison.evidence_diff.length === 0 ? (
                  <p className="text-xs text-slate-500">No evidence items attached in either version.</p>
                ) : (
                  <div className="space-y-2">
                    {comparison.evidence_diff.map((item) => (
                      <div
                        key={item.evidence_id}
                        className={cn(
                          'flex items-center justify-between rounded-lg p-2.5 text-xs ring-1 ring-inset',
                          item.status === 'ADDED_IN_V2'
                            ? 'bg-emerald-50 text-emerald-900 ring-emerald-200'
                            : item.status === 'REMOVED_IN_V2'
                            ? 'bg-rose-50 text-rose-900 ring-rose-200'
                            : 'bg-slate-50 text-slate-700 ring-slate-200',
                        )}
                      >
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="font-bold">{item.title}</span>
                            <span className="rounded bg-white/80 px-1.5 py-0.5 font-mono text-[10px] font-semibold">
                              {item.evidence_type}
                            </span>
                            <span className="text-[10px] opacity-75">({item.source_name})</span>
                          </div>
                          {item.summary && (
                            <p className="mt-0.5 text-[11px] opacity-80">{item.summary}</p>
                          )}
                        </div>

                        <span
                          className={cn(
                            'shrink-0 rounded px-2 py-0.5 text-[10px] font-extrabold uppercase tracking-wider',
                            item.status === 'ADDED_IN_V2'
                              ? 'bg-emerald-200/60 text-emerald-900'
                              : item.status === 'REMOVED_IN_V2'
                              ? 'bg-rose-200/60 text-rose-900'
                              : 'bg-slate-200/60 text-slate-800',
                          )}
                        >
                          {item.status.replace(/_/g, ' ')}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Conflict Findings Differential */}
              <div className="rounded-xl border border-slate-200 p-4">
                <div className="flex items-center gap-2 mb-3">
                  <AlertTriangle className="h-4 w-4 text-amber-600" />
                  <h4 className="text-xs font-bold uppercase tracking-wider text-slate-900">
                    Conflict Findings Trajectory
                  </h4>
                </div>

                {comparison.conflict_diff.length === 0 ? (
                  <p className="text-xs text-slate-500">Zero cross-source conflicts present in both versions.</p>
                ) : (
                  <div className="space-y-2">
                    {comparison.conflict_diff.map((c) => (
                      <div
                        key={c.code}
                        className={cn(
                          'rounded-lg p-3 text-xs ring-1 ring-inset',
                          c.status === 'RESOLVED'
                            ? 'bg-emerald-50/70 text-emerald-900 ring-emerald-200'
                            : c.status === 'NEW'
                            ? 'bg-rose-50/70 text-rose-900 ring-rose-200'
                            : 'bg-amber-50/50 text-slate-800 ring-amber-200',
                        )}
                      >
                        <div className="flex items-center justify-between">
                          <div className="flex items-center gap-2">
                            <span className="font-bold">{c.title}</span>
                            <span className="rounded bg-white/80 px-1.5 py-0.5 font-mono text-[10px] font-semibold">
                              {c.code}
                            </span>
                          </div>
                          <span
                            className={cn(
                              'rounded px-2 py-0.5 text-[10px] font-bold uppercase',
                              c.status === 'RESOLVED'
                                ? 'bg-emerald-200/80 text-emerald-900'
                                : c.status === 'NEW'
                                ? 'bg-rose-200/80 text-rose-900'
                                : 'bg-amber-200/80 text-amber-900',
                            )}
                          >
                            {c.status}
                          </span>
                        </div>
                        <p className="mt-1 text-[11px] opacity-80">{c.description}</p>
                        {c.citations && c.citations.length > 0 && (
                          <div className="mt-2">
                            <CitationChips
                              citations={c.citations}
                              onInspectCitation={onInspectCitation}
                              compact
                            />
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Side-by-Side Narrative Comparison */}
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="rounded-xl border border-slate-200 bg-slate-50/40 p-4">
                  <div className="flex items-center justify-between border-b border-slate-200/80 pb-2 mb-2">
                    <span className="text-xs font-bold text-slate-700">v{v1} Executive Narrative</span>
                    <span className="text-[10px] font-mono text-slate-500">{comparison.v1_provider}</span>
                  </div>
                  <p className="text-xs text-slate-600 leading-relaxed font-mono">
                    {comparison.v1_summary}
                  </p>
                </div>

                <div className="rounded-xl border border-indigo-200 bg-indigo-50/20 p-4">
                  <div className="flex items-center justify-between border-b border-indigo-100 pb-2 mb-2">
                    <span className="text-xs font-bold text-indigo-950">v{v2} Executive Narrative</span>
                    <span className="text-[10px] font-mono text-indigo-600">{comparison.v2_provider}</span>
                  </div>
                  <p className="text-xs text-slate-700 leading-relaxed font-mono">
                    {comparison.v2_summary}
                  </p>
                </div>
              </div>
            </>
          )}
        </div>

        {/* Modal Footer */}
        <div className="flex items-center justify-end border-t border-slate-100 px-6 py-4">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-bold text-white hover:bg-slate-800 transition shadow-xs"
          >
            Close Comparison
          </button>
        </div>
      </div>
    </div>
  )
}
