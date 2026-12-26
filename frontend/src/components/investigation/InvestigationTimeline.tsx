import { useState, useEffect } from 'react'
import {
  Clock,
  Sparkles,
  ShieldCheck,
  UploadCloud,
  FileText,
  UserCheck,
  UserX,
  MessageSquareQuote,
  Scale,
  GitCompare,
  ChevronDown,
  ChevronUp,
  Filter,
  RefreshCw,
  Hash,
  AlertCircle,
} from 'lucide-react'
import { api } from '../../api/client'
import type {
  DisputeTimelineResponse,
  InvestigationRun,
  SourceCitation,
  TimelineEvent,
} from '../../types'
import { formatDateTime, cn } from '../../lib/format'
import { CitationChips } from './CitationChips'

interface InvestigationTimelineProps {
  disputeId: string
  investigations: InvestigationRun[]
  onInspectCitation?: (citation: SourceCitation) => void
  onOpenVersionComparison?: (v1: number, v2: number) => void
}

type FilterType = 'ALL' | 'ANALYST' | 'INVESTIGATION' | 'EVIDENCE' | 'AI'

export function InvestigationTimeline({
  disputeId,
  investigations,
  onInspectCitation,
  onOpenVersionComparison,
}: InvestigationTimelineProps) {
  const [data, setData] = useState<DisputeTimelineResponse | null>(null)
  const [loading, setLoading] = useState<boolean>(true)
  const [error, setError] = useState<string | null>(null)
  const [filter, setFilter] = useState<FilterType>('ALL')
  const [expandedEvents, setExpandedEvents] = useState<Set<string>>(new Set())

  const fetchTimeline = async () => {
    setLoading(true)
    setError(null)
    try {
      const resp = await api.getTimeline(disputeId)
      setData(resp)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to fetch timeline')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchTimeline()
  }, [disputeId, investigations.length])

  const toggleExpand = (eventId: string) => {
    setExpandedEvents((prev) => {
      const next = new Set(prev)
      if (next.has(eventId)) next.delete(eventId)
      else next.add(eventId)
      return next
    })
  }

  const getEventIcon = (type: string) => {
    switch (type) {
      case 'CASE_CREATED':
        return <FileText className="h-4 w-4 text-sky-600" />
      case 'INVESTIGATION_RUN':
        return <Scale className="h-4 w-4 text-indigo-600" />
      case 'REASSESSMENT_TRIGGERED':
        return <Sparkles className="h-4 w-4 text-amber-600" />
      case 'EVIDENCE_UPLOADED':
        return <UploadCloud className="h-4 w-4 text-purple-600" />
      case 'EVIDENCE_ADDED':
      case 'EVIDENCE_CONFIRMED':
        return <ShieldCheck className="h-4 w-4 text-emerald-600" />
      case 'HUMAN_APPROVAL':
        return <UserCheck className="h-4 w-4 text-teal-600" />
      case 'HUMAN_REJECTION':
      case 'HUMAN_ESCALATION':
        return <UserX className="h-4 w-4 text-rose-600" />
      case 'AI_ASSISTANT_QUERY':
        return <MessageSquareQuote className="h-4 w-4 text-blue-600" />
      default:
        return <Clock className="h-4 w-4 text-slate-500" />
    }
  }

  const getEventBadgeColor = (type: string) => {
    switch (type) {
      case 'CASE_CREATED':
        return 'bg-sky-50 text-sky-700 ring-sky-200'
      case 'INVESTIGATION_RUN':
        return 'bg-indigo-50 text-indigo-700 ring-indigo-200'
      case 'REASSESSMENT_TRIGGERED':
        return 'bg-amber-50 text-amber-700 ring-amber-200'
      case 'EVIDENCE_UPLOADED':
        return 'bg-purple-50 text-purple-700 ring-purple-200'
      case 'EVIDENCE_ADDED':
      case 'EVIDENCE_CONFIRMED':
        return 'bg-emerald-50 text-emerald-700 ring-emerald-200'
      case 'HUMAN_APPROVAL':
        return 'bg-teal-50 text-teal-700 ring-teal-200'
      case 'HUMAN_REJECTION':
      case 'HUMAN_ESCALATION':
        return 'bg-rose-50 text-rose-700 ring-rose-200'
      case 'AI_ASSISTANT_QUERY':
        return 'bg-blue-50 text-blue-700 ring-blue-200'
      default:
        return 'bg-slate-50 text-slate-700 ring-slate-200'
    }
  }

  const matchesFilter = (evt: TimelineEvent) => {
    if (filter === 'ALL') return true
    if (filter === 'ANALYST')
      return (
        evt.actor_type === 'ANALYST' ||
        evt.event_type.startsWith('HUMAN_') ||
        evt.event_type.startsWith('EVIDENCE_')
      )
    if (filter === 'INVESTIGATION')
      return (
        evt.event_type === 'INVESTIGATION_RUN' ||
        evt.event_type === 'REASSESSMENT_TRIGGERED' ||
        evt.event_type === 'CASE_CREATED'
      )
    if (filter === 'EVIDENCE')
      return (
        evt.event_type === 'EVIDENCE_UPLOADED' ||
        evt.event_type === 'EVIDENCE_ADDED' ||
        evt.event_type === 'EVIDENCE_CONFIRMED'
      )
    if (filter === 'AI')
      return (
        evt.event_type === 'AI_ASSISTANT_QUERY' ||
        evt.actor_type === 'AI_AGENT' ||
        evt.event_type === 'REASSESSMENT_TRIGGERED'
      )
    return true
  }

  const filteredEvents = data?.events.filter(matchesFilter) ?? []

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      {/* Header & Controls */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between border-b border-slate-100 pb-5">
        <div>
          <div className="flex items-center gap-2">
            <Clock className="h-5 w-5 text-indigo-600" />
            <h2 className="text-base font-bold text-slate-900">
              Investigation Timeline & Reassessment History
            </h2>
            {data && (
              <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700 ring-1 ring-inset ring-indigo-200">
                {data.total_events} events
              </span>
            )}
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Chronological audit trail of case intake, evidence ingestion, deterministic reassessments, and human decisions.
          </p>
        </div>

        {/* Action Controls */}
        <div className="flex items-center gap-2">
          {investigations.length > 1 && onOpenVersionComparison && (
            <button
              type="button"
              onClick={() => onOpenVersionComparison(1, investigations.length)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-200 bg-indigo-50/80 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 transition shadow-xs"
            >
              <GitCompare className="h-3.5 w-3.5" />
              Compare Versions (v1 vs v{investigations.length})
            </button>
          )}

          <button
            type="button"
            onClick={fetchTimeline}
            disabled={loading}
            title="Refresh Timeline"
            className="inline-flex items-center justify-center rounded-lg border border-slate-200 bg-white p-1.5 text-slate-600 hover:bg-slate-50 hover:text-slate-900 transition"
          >
            <RefreshCw className={cn('h-3.5 w-3.5', loading && 'animate-spin')} />
          </button>
        </div>
      </div>

      {/* Filter Tabs */}
      <div className="mt-4 flex flex-wrap items-center gap-1.5 pb-4 border-b border-slate-100">
        <Filter className="h-3.5 w-3.5 text-slate-400 mr-1" />
        {(
          [
            { id: 'ALL', label: 'All Events' },
            { id: 'INVESTIGATION', label: 'Investigation Runs' },
            { id: 'EVIDENCE', label: 'Evidence & Uploads' },
            { id: 'ANALYST', label: 'Analyst & Human Gate' },
            { id: 'AI', label: 'AI Assistant & Copilot' },
          ] as const
        ).map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setFilter(tab.id)}
            className={cn(
              'rounded-lg px-2.5 py-1 text-xs font-medium transition',
              filter === tab.id
                ? 'bg-slate-900 text-white shadow-xs'
                : 'bg-slate-100 text-slate-600 hover:bg-slate-200 hover:text-slate-900',
            )}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Loading & Error States */}
      {loading && !data && (
        <div className="flex flex-col items-center justify-center py-16 text-slate-500">
          <RefreshCw className="h-6 w-6 animate-spin text-indigo-600 mb-2" />
          <p className="text-sm font-medium">Reconstructing case timeline...</p>
        </div>
      )}

      {error && (
        <div className="mt-4 rounded-lg bg-rose-50 p-4 border border-rose-200 text-xs text-rose-800 flex items-start gap-2">
          <AlertCircle className="h-4 w-4 text-rose-600 shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold">Failed to load timeline:</span> {error}
          </div>
        </div>
      )}

      {/* Empty State */}
      {!loading && !error && filteredEvents.length === 0 && (
        <div className="py-12 text-center text-xs text-slate-500">
          No events match the selected filter.
        </div>
      )}

      {/* Vertical Timeline */}
      {!loading && filteredEvents.length > 0 && (
        <div className="relative mt-6 space-y-6 before:absolute before:inset-0 before:left-3.5 before:w-0.5 before:bg-slate-200">
          {filteredEvents.map((evt) => {
            const isExpanded = expandedEvents.has(evt.event_id)
            const isReassessment = evt.event_type === 'REASSESSMENT_TRIGGERED'
            const hasCitations = evt.citations && evt.citations.length > 0
            const hasMetadata = Object.keys(evt.metadata || {}).length > 0

            return (
              <div key={evt.event_id} className="relative flex items-start gap-4">
                {/* Timeline node icon */}
                <div
                  className={cn(
                    'relative z-10 flex h-7 w-7 shrink-0 items-center justify-center rounded-full border-2 border-white bg-slate-100 shadow-xs ring-1 ring-slate-200',
                  )}
                >
                  {getEventIcon(evt.event_type)}
                </div>

                {/* Event Card */}
                <div className="flex-1 rounded-xl border border-slate-200/80 bg-slate-50/50 p-4 hover:border-slate-300 hover:bg-slate-50 transition shadow-2xs">
                  {/* Top Bar: Event Type Badge, Version Badge, Timestamp */}
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span
                        className={cn(
                          'rounded-md px-2 py-0.5 text-[11px] font-semibold ring-1 ring-inset',
                          getEventBadgeColor(evt.event_type),
                        )}
                      >
                        {evt.event_type.replace(/_/g, ' ')}
                      </span>

                      {evt.related_version && (
                        <span className="rounded-md bg-indigo-100 px-2 py-0.5 text-[11px] font-bold text-indigo-800 ring-1 ring-inset ring-indigo-200">
                          v{evt.related_version}
                        </span>
                      )}

                      <span className="text-[11px] text-slate-500 font-medium">
                        by <strong className="text-slate-700">{evt.actor}</strong>
                      </span>
                    </div>

                    <span className="text-[11px] font-mono text-slate-400">
                      {formatDateTime(evt.timestamp)}
                    </span>
                  </div>

                  {/* Title & Description */}
                  <h3 className="mt-2 text-sm font-bold text-slate-900">{evt.title}</h3>
                  <p className="mt-1 text-xs leading-relaxed text-slate-600">
                    {evt.description}
                  </p>

                  {/* Reassessment Action Quick CTA */}
                  {isReassessment && evt.related_version && evt.related_version > 1 && onOpenVersionComparison && (
                    <div className="mt-2.5 pt-2 border-t border-slate-200/60 flex items-center justify-between">
                      <span className="text-[11px] text-slate-500 font-medium">
                        Version transition: v{evt.related_version - 1} → v{evt.related_version}
                      </span>
                      <button
                        type="button"
                        onClick={() => onOpenVersionComparison(evt.related_version! - 1, evt.related_version!)}
                        className="inline-flex items-center gap-1 rounded bg-indigo-50 px-2 py-1 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100 transition ring-1 ring-inset ring-indigo-200/60"
                      >
                        <GitCompare className="h-3 w-3" />
                        Compare v{evt.related_version - 1} vs v{evt.related_version}
                      </button>
                    </div>
                  )}

                  {/* Citations if available */}
                  {hasCitations && (
                    <div className="mt-2.5">
                      <CitationChips
                        citations={evt.citations}
                        onInspectCitation={onInspectCitation}
                        compact
                      />
                    </div>
                  )}

                  {/* Expandable Technical Details / Metadata */}
                  {(hasMetadata || evt.related_evidence_ids?.length > 0) && (
                    <div className="mt-3 pt-2 border-t border-slate-200/60">
                      <button
                        type="button"
                        onClick={() => toggleExpand(evt.event_id)}
                        className="inline-flex items-center gap-1 text-[11px] font-semibold text-slate-500 hover:text-slate-800 transition"
                      >
                        {isExpanded ? (
                          <>
                            <ChevronUp className="h-3.5 w-3.5" /> Hide Raw Audit Parameters
                          </>
                        ) : (
                          <>
                            <ChevronDown className="h-3.5 w-3.5" /> View Audit Parameters & SHA-256
                          </>
                        )}
                      </button>

                      {isExpanded && (
                        <div className="mt-2 rounded-lg bg-white p-2.5 border border-slate-200 font-mono text-[10px] text-slate-700 space-y-1">
                          {Boolean(evt.metadata.sha256_checksum) && (
                            <div className="flex items-center gap-1.5 text-slate-600">
                              <Hash className="h-3 w-3 text-slate-400" />
                              <span>SHA-256:</span>
                              <span className="text-slate-900 font-bold break-all">
                                {String(evt.metadata.sha256_checksum)}
                              </span>
                            </div>
                          )}
                          {evt.metadata.upload_id !== undefined && (
                            <div>Upload ID: {String(evt.metadata.upload_id)}</div>
                          )}
                          {evt.metadata.provider_name !== undefined && (
                            <div>AI Synthesis: {String(evt.metadata.provider_name)}</div>
                          )}
                          {evt.metadata.confidence_score !== undefined && (
                            <div>Confidence Score: {String(evt.metadata.confidence_score)}%</div>
                          )}
                          {evt.related_evidence_ids?.length > 0 && (
                            <div>Associated Evidence: {evt.related_evidence_ids.join(', ')}</div>
                          )}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
