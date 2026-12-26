import { Link2 } from 'lucide-react'
import type { SourceCitation } from '../../types'
import { cn } from '../../lib/format'

interface CitationChipsProps {
  citations: SourceCitation[]
  onInspectCitation?: (citation: SourceCitation) => void
  compact?: boolean
}

const STRENGTH_STYLES = {
  HIGH: 'bg-emerald-50 text-emerald-700 ring-emerald-200 hover:bg-emerald-100',
  MEDIUM: 'bg-amber-50 text-amber-700 ring-amber-200 hover:bg-amber-100',
  LOW: 'bg-slate-100 text-slate-600 ring-slate-200 hover:bg-slate-200',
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
          title={`${c.source_type} • ${c.record_id} • ${c.field_path}\nStrength: ${c.evidence_strength}\n"${c.excerpt}"`}
          className={cn(
            'inline-flex max-w-full items-center gap-1 rounded-md px-2 py-0.5 font-mono text-[10px] font-medium ring-1 ring-inset transition',
            STRENGTH_STYLES[c.evidence_strength],
            onInspectCitation ? 'cursor-pointer' : 'cursor-default',
          )}
        >
          <Link2 className="h-2.5 w-2.5 shrink-0 opacity-75" />
          <span className="font-bold">{c.record_id}</span>
          <span className="truncate opacity-75">.{c.field_path}</span>
        </button>
      ))}
    </div>
  )
}
