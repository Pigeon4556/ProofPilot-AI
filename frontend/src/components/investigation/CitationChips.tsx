import { Link2 } from 'lucide-react'
import type { SourceCitation } from '../../types'
import { cn } from '../../lib/format'

interface CitationChipsProps {
  citations: SourceCitation[]
  onInspectCitation?: (citation: SourceCitation) => void
  compact?: boolean
}

const STRENGTH_STYLES = {
  HIGH: 'bg-emerald-50 text-emerald-800 ring-emerald-300/80 hover:bg-emerald-100 hover:ring-emerald-400 dark:bg-emerald-950/70 dark:text-emerald-300 dark:ring-emerald-700/60 dark:hover:bg-emerald-900/60',
  MEDIUM: 'bg-amber-50 text-amber-800 ring-amber-300/80 hover:bg-amber-100 hover:ring-amber-400 dark:bg-amber-950/70 dark:text-amber-300 dark:ring-amber-700/60 dark:hover:bg-amber-900/60',
  LOW: 'bg-slate-100 text-slate-800 ring-slate-300/80 hover:bg-slate-200 hover:ring-slate-400 dark:bg-slate-800/80 dark:text-slate-200 dark:ring-slate-600/60 dark:hover:bg-slate-700/80',
} as const

export function CitationChips({
  citations,
  onInspectCitation,
  compact = false,
}: CitationChipsProps) {
  if (!citations || citations.length === 0) return null

  return (
    <div className={cn('flex flex-wrap gap-1.5', compact ? 'mt-1.5' : 'mt-2.5')}>
      {citations.map((c, idx) => (
        <button
          key={`${c.source_type}-${c.record_id}-${c.field_path}-${idx}`}
          type="button"
          onClick={() => onInspectCitation?.(c)}
          aria-label={`Inspect ${c.source_type} record ${c.record_id} field ${c.field_path}`}
          title={`Click to inspect source record:\n${c.source_type} • ${c.record_id} • ${c.field_path}\nStrength: ${c.evidence_strength}\n"${c.excerpt}"`}
          className={cn(
            'inline-flex max-w-full items-center gap-1 rounded-md px-2 py-0.5 font-mono text-[10px] font-medium ring-1 ring-inset shadow-xs transition select-none',
            STRENGTH_STYLES[c.evidence_strength],
            onInspectCitation ? 'cursor-pointer' : 'cursor-default',
          )}
        >
          <Link2 className="h-2.5 w-2.5 shrink-0 opacity-80" />
          <span className="font-bold">{c.record_id}</span>
          <span className="truncate opacity-80">.{c.field_path}</span>
        </button>
      ))}
    </div>
  )
}
