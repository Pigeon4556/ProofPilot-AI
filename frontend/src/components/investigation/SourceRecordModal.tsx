import { useState } from 'react'
import { Check, Code2, Copy, Database, FileText, Link2, X } from 'lucide-react'
import type { CitationSourceType, SourceCitation, SourceSnapshot } from '../../types'
import { cn, formatDateTime } from '../../lib/format'

interface SourceRecordModalProps {
  title: string
  subtitle?: string
  sourceType?: CitationSourceType
  recordIds: string[]
  rawData: unknown
  highlightCitation?: SourceCitation | null
  snapshot?: SourceSnapshot | null
  onClose: () => void
}

export function SourceRecordModal({
  title,
  subtitle,
  sourceType,
  recordIds,
  rawData,
  highlightCitation,
  snapshot,
  onClose,
}: SourceRecordModalProps) {
  const [view, setView] = useState<'structured' | 'json'>('structured')
  const [copied, setCopied] = useState(false)

  const jsonText = JSON.stringify(rawData ?? {}, null, 2)

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(jsonText)
      setCopied(true)
      window.setTimeout(() => setCopied(false), 1800)
    } catch {
      setCopied(false)
    }
  }

  const renderValue = (val: unknown): string => {
    if (val === null || val === undefined) return 'null'
    if (typeof val === 'boolean') return val ? 'true' : 'false'
    if (typeof val === 'object') return JSON.stringify(val)
    return String(val)
  }

  const records = Array.isArray(rawData)
    ? rawData
    : rawData && typeof rawData === 'object'
    ? [rawData]
    : []

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-sm"
      onClick={onClose}
    >
      <div
        className="flex max-h-[88vh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-elevated"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-4 border-b border-slate-100 px-6 py-4">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
              <Database className="h-5 w-5" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-base font-semibold text-slate-900">{title}</h2>
                {sourceType && (
                  <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[10px] font-bold text-slate-700">
                    {sourceType}
                  </span>
                )}
              </div>
              {subtitle && <p className="mt-0.5 text-xs text-slate-500">{subtitle}</p>}
              {recordIds.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {recordIds.map((id) => (
                    <span
                      key={id}
                      className="rounded-md bg-indigo-50 px-2 py-0.5 font-mono text-[10px] font-bold text-indigo-700 ring-1 ring-indigo-200"
                    >
                      {id}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Cited field callout */}
        {highlightCitation && (
          <div className="border-b border-emerald-200/70 bg-emerald-50/70 px-6 py-3">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-emerald-800">
              <Link2 className="h-3.5 w-3.5" />
              Referenced Citation ({highlightCitation.evidence_strength} strength)
            </div>
            <div className="mt-1 flex flex-wrap items-center gap-2 font-mono text-xs text-emerald-950">
              <span className="rounded bg-white px-1.5 py-0.5 font-bold ring-1 ring-emerald-200">
                {highlightCitation.record_id}
              </span>
              <span className="rounded bg-white px-1.5 py-0.5 ring-1 ring-emerald-200">
                {highlightCitation.field_path}
              </span>
            </div>
            <p className="mt-1 text-xs text-emerald-900">"{highlightCitation.excerpt}"</p>
          </div>
        )}

        {/* Toolbar */}
        <div className="flex items-center justify-between border-b border-slate-100 bg-slate-50/70 px-6 py-2.5">
          <div className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5">
            <button
              type="button"
              onClick={() => setView('structured')}
              className={cn(
                'inline-flex items-center gap-1.5 rounded-md px-3 py-1 text-xs font-medium transition',
                view === 'structured'
                  ? 'bg-slate-900 text-white'
                  : 'text-slate-600 hover:text-slate-900',
              )}
            >
              <FileText className="h-3.5 w-3.5" />
              Structured View
            </button>
            <button
              type="button"
              onClick={() => setView('json')}
              className={cn(
                'inline-flex items-center gap-1.5 rounded-md px-3 py-1 text-xs font-medium transition',
                view === 'json'
                  ? 'bg-slate-900 text-white'
                  : 'text-slate-600 hover:text-slate-900',
              )}
            >
              <Code2 className="h-3.5 w-3.5" />
              Raw JSON
            </button>
          </div>

          <button
            type="button"
            onClick={() => void handleCopy()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
            {copied ? 'Copied JSON' : 'Copy JSON'}
          </button>
        </div>

        {/* Content */}
        <div className="scrollbar-thin flex-1 overflow-y-auto p-6">
          {view === 'json' ? (
            <pre className="overflow-x-auto rounded-xl bg-slate-950 p-4 font-mono text-[11px] leading-relaxed text-emerald-200">
              {jsonText}
            </pre>
          ) : (
            <div className="space-y-4">
              {snapshot && (
                <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 text-xs text-slate-700">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900">Source Snapshot Summary</span>
                    <span className="font-mono text-[10px] text-slate-500">
                      Updated {formatDateTime(snapshot.last_updated)}
                    </span>
                  </div>
                  <p className="mt-1">{snapshot.summary}</p>
                </div>
              )}

              {records.length === 0 ? (
                <p className="text-xs text-slate-500">No underlying record found for this source.</p>
              ) : (
                records.map((rec, idx) => {
                  const obj = rec as Record<string, unknown>
                  return (
                    <div
                      key={idx}
                      className="overflow-hidden rounded-xl border border-slate-200 bg-white"
                    >
                      {Array.isArray(rawData) && (
                        <div className="border-b border-slate-100 bg-slate-50 px-4 py-2 font-mono text-[11px] font-bold text-indigo-700">
                          Record #{idx + 1}
                          {typeof obj.evidence_id === 'string' ? ` — ${obj.evidence_id}` : ''}
                        </div>
                      )}
                      <div className="divide-y divide-slate-100">
                        {Object.entries(obj).map(([key, val]) => {
                          const isHighlighted =
                            highlightCitation?.field_path === key ||
                            highlightCitation?.field_path.startsWith(`${key}.`) ||
                            highlightCitation?.field_path.startsWith(`${key}[`)
                          return (
                            <div
                              key={key}
                              className={cn(
                                'grid gap-2 px-4 py-2.5 text-xs sm:grid-cols-12',
                                isHighlighted && 'bg-emerald-50/70',
                              )}
                            >
                              <div className="font-mono font-semibold text-slate-600 sm:col-span-4">
                                {key}
                                {isHighlighted && (
                                  <span className="ml-1.5 rounded bg-emerald-200 px-1 py-0.5 text-[9px] font-bold text-emerald-900">
                                    CITED
                                  </span>
                                )}
                              </div>
                              <div className="break-all font-mono text-[11px] text-slate-900 sm:col-span-8">
                                {Array.isArray(val) || (val && typeof val === 'object') ? (
                                  <pre className="whitespace-pre-wrap rounded-lg bg-slate-50 p-2 text-[11px] text-slate-800 ring-1 ring-slate-200/70">
                                    {JSON.stringify(val, null, 2)}
                                  </pre>
                                ) : (
                                  renderValue(val)
                                )}
                              </div>
                            </div>
                          )
                        })}
                      </div>
                    </div>
                  )
                })
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
