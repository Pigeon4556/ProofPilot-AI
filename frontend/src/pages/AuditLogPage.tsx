import { useMemo, useState } from 'react'
import { Activity, Filter } from 'lucide-react'
import type { AuditLogEntry } from '../types'
import { cn, formatDateTime } from '../lib/format'
import { Card, SectionHeader } from '../components/ui/Primitives'

interface AuditLogPageProps {
  logs: AuditLogEntry[]
  onSelectDispute: (id: string) => void
}

const EVENT_COLORS: Record<AuditLogEntry['event_type'], string> = {
  INVESTIGATION_RUN: 'bg-slate-100 text-slate-700 ring-slate-200',
  EVIDENCE_ADDED: 'bg-amber-50 text-amber-700 ring-amber-200',
  REASSESSMENT_TRIGGERED: 'bg-indigo-50 text-indigo-700 ring-indigo-200',
  HUMAN_APPROVAL: 'bg-emerald-50 text-emerald-700 ring-emerald-200',
  SYSTEM_RESET: 'bg-rose-50 text-rose-700 ring-rose-200',
}

export function AuditLogPage({ logs, onSelectDispute }: AuditLogPageProps) {
  const [filter, setFilter] = useState<string>('ALL')

  const filtered = useMemo(
    () => (filter === 'ALL' ? logs : logs.filter((l) => l.event_type === filter)),
    [logs, filter],
  )

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900">Audit Trail</h1>
          <p className="mt-0.5 text-sm text-slate-500">
            Immutable chronological record of every automated investigation, evidence attachment, reassessment, and human sign-off.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Filter className="h-4 w-4 text-slate-400" />
          <select
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
          >
            <option value="ALL">All Events ({logs.length})</option>
            <option value="INVESTIGATION_RUN">Investigations</option>
            <option value="EVIDENCE_ADDED">Evidence Added</option>
            <option value="REASSESSMENT_TRIGGERED">Reassessments</option>
            <option value="HUMAN_APPROVAL">Human Approvals</option>
            <option value="SYSTEM_RESET">System Resets</option>
          </select>
        </div>
      </div>

      <Card className="overflow-hidden">
        <SectionHeader
          icon={<Activity className="h-4 w-4 text-indigo-600" />}
          title="Chronological Event Stream"
          subtitle={`${filtered.length} recorded event(s)`}
        />
        <div className="divide-y divide-slate-100">
          {filtered.map((entry) => (
            <div key={entry.audit_id} className="flex flex-wrap items-start justify-between gap-4 px-5 py-4">
              <div className="max-w-3xl space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span
                    className={cn(
                      'rounded-full px-2.5 py-0.5 font-mono text-[10px] font-bold ring-1 ring-inset',
                      EVENT_COLORS[entry.event_type],
                    )}
                  >
                    {entry.event_type}
                  </span>
                  {entry.dispute_id && (
                    <button
                      onClick={() => onSelectDispute(entry.dispute_id!)}
                      className="rounded bg-indigo-50 px-2 py-0.5 font-mono text-[11px] font-bold text-indigo-700 hover:bg-indigo-100"
                    >
                      {entry.dispute_id}
                    </button>
                  )}
                  <span className="font-mono text-[10px] text-slate-400">{entry.audit_id}</span>
                </div>
                <h4 className="text-sm font-semibold text-slate-900">{entry.title}</h4>
                <p className="text-xs text-slate-600">{entry.detail}</p>
              </div>
              <div className="text-right text-[11px] text-slate-500">
                <div className="font-medium text-slate-700">{entry.actor}</div>
                <div className="font-mono">{formatDateTime(entry.timestamp)}</div>
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  )
}
