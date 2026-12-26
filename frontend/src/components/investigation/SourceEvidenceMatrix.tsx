import { AlertTriangle, CheckCircle2, Database, ExternalLink, HelpCircle, ShieldAlert } from 'lucide-react'
import type { SourceSnapshot } from '../../types'
import { cn, formatDateTime } from '../../lib/format'
import { Card, SectionHeader } from '../ui/Primitives'

interface SourceEvidenceMatrixProps {
  snapshots: SourceSnapshot[]
  onInspectSource?: (snapshot: SourceSnapshot) => void
}

export function SourceEvidenceMatrix({ snapshots, onInspectSource }: SourceEvidenceMatrixProps) {
  return (
    <Card className="overflow-hidden">
      <SectionHeader
        icon={<Database className="h-4 w-4 text-indigo-600" />}
        title="Multi-Source Independent Evidence Matrix"
        subtitle={`${snapshots.length} independent data sources cross-checked. Click any source card to inspect its underlying raw record.`}
      />
      <div className="grid gap-3.5 p-5 sm:grid-cols-2 xl:grid-cols-3">
        {snapshots.map((src) => {
          const config = {
            VERIFIED: {
              badge: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
              border: 'border-slate-200 hover:border-indigo-400 hover:shadow-sm',
              icon: CheckCircle2,
              iconColor: 'text-emerald-600',
            },
            CONFLICT: {
              badge: 'bg-rose-50 text-rose-700 ring-rose-200',
              border: 'border-rose-200 bg-rose-50/20 hover:border-rose-400 hover:shadow-sm',
              icon: AlertTriangle,
              iconColor: 'text-rose-600',
            },
            INCONCLUSIVE: {
              badge: 'bg-amber-50 text-amber-700 ring-amber-200',
              border: 'border-amber-200 bg-amber-50/20 hover:border-amber-400 hover:shadow-sm',
              icon: HelpCircle,
              iconColor: 'text-amber-600',
            },
            FLAGGED: {
              badge: 'bg-rose-100 text-rose-800 ring-rose-300',
              border: 'border-rose-300 bg-rose-50/30 hover:border-rose-500 hover:shadow-sm',
              icon: ShieldAlert,
              iconColor: 'text-rose-700',
            },
          }[src.status]
          const Icon = config.icon

          return (
            <button
              key={src.source_key}
              type="button"
              onClick={() => onInspectSource?.(src)}
              className={cn(
                'group flex flex-col rounded-xl border p-4 text-left transition',
                onInspectSource ? 'cursor-pointer' : 'cursor-default',
                config.border,
              )}
            >
              <div className="flex w-full items-start justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Icon className={cn('h-4 w-4 shrink-0', config.iconColor)} />
                  <h4 className="text-xs font-semibold text-slate-900 group-hover:text-indigo-900">
                    {src.source_label}
                  </h4>
                </div>
                <span className={cn('rounded-full px-2 py-0.5 font-mono text-[10px] font-bold ring-1 ring-inset', config.badge)}>
                  {src.status}
                </span>
              </div>

              {src.record_ids && src.record_ids.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1">
                  {src.record_ids.map((rid) => (
                    <span
                      key={rid}
                      className="rounded bg-indigo-50 px-1.5 py-0.5 font-mono text-[10px] font-bold text-indigo-700 ring-1 ring-indigo-200/80"
                    >
                      {rid}
                    </span>
                  ))}
                </div>
              )}

              <p className="mt-2 text-xs leading-relaxed text-slate-600">{src.summary}</p>
              <div className="mt-3 w-full space-y-1 border-t border-slate-200/70 pt-2.5 text-[11px]">
                {Object.entries(src.key_fields).map(([k, v]) => (
                  <div key={k} className="flex items-center justify-between gap-2">
                    <span className="text-slate-500">{k}</span>
                    <span className="max-w-[60%] truncate font-mono font-medium text-slate-800">{v}</span>
                  </div>
                ))}
              </div>
              <div className="mt-auto flex w-full items-center justify-between pt-3 font-mono text-[10px] text-slate-400">
                <span>Updated {formatDateTime(src.last_updated)}</span>
                <span className="inline-flex items-center gap-1 font-sans text-[11px] font-semibold text-indigo-600 opacity-80 group-hover:opacity-100">
                  Inspect Record
                  <ExternalLink className="h-3 w-3" />
                </span>
              </div>
            </button>
          )
        })}
      </div>
    </Card>
  )
}
