import { CheckCircle2, Database, FileJson, Tag } from 'lucide-react'
import type { SourcesResponse } from '../types'
import { cn, formatCurrency } from '../lib/format'
import { Card, SectionHeader } from '../components/ui/Primitives'

export function SourcesPage({ data }: { data: SourcesResponse }) {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-slate-900">
          Independent Data Sources & Promo Catalog
        </h1>
        <p className="mt-0.5 text-sm text-slate-500">
          ProofPilot AI queries separate local JSON repositories—never a single flattened object—to detect real cross-source discrepancies.
        </p>
      </div>

      {/* Connected Source Cards */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {data.sources.map((src) => (
          <Card key={src.id} className="p-5">
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
                  <Database className="h-4 w-4" />
                </div>
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">{src.name}</h3>
                  <p className="flex items-center gap-1 font-mono text-[11px] text-slate-500">
                    <FileJson className="h-3 w-3" />
                    backend/data/seed/{src.file}
                  </p>
                </div>
              </div>
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 font-mono text-[10px] font-bold text-emerald-700 ring-1 ring-emerald-200">
                <CheckCircle2 className="h-3 w-3" />
                {src.status}
              </span>
            </div>
            <p className="mt-3 text-xs leading-relaxed text-slate-600">{src.description}</p>
            <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 text-xs">
              <span className="font-mono text-slate-500">{src.mode}</span>
              <span className="font-mono font-bold text-slate-900">{src.record_count} records</span>
            </div>
          </Card>
        ))}
      </div>

      {/* Promo Rules Catalog */}
      <Card className="overflow-hidden">
        <SectionHeader
          icon={<Tag className="h-4 w-4 text-indigo-600" />}
          title="Promotional Rules Catalog"
          subtitle="Active & expired promotional policies enforced by the bill verifier"
        />
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-100 bg-slate-50/70 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                <th className="px-5 py-3">Code</th>
                <th className="px-3 py-3">Offer</th>
                <th className="px-3 py-3">Min Spend</th>
                <th className="px-3 py-3">Max Cap</th>
                <th className="px-3 py-3">Valid Window</th>
                <th className="px-3 py-3">Stackable</th>
                <th className="px-3 py-3">Clawback</th>
                <th className="px-5 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.promo_offers.map((p) => (
                <tr key={p.promo_code}>
                  <td className="px-5 py-3.5 font-mono font-bold text-indigo-700">{p.promo_code}</td>
                  <td className="px-3 py-3.5">
                    <div className="font-semibold text-slate-900">{p.title}</div>
                    <div className="text-[11px] text-slate-500">{p.description}</div>
                  </td>
                  <td className="px-3 py-3.5 font-mono">{formatCurrency(p.min_spend)}</td>
                  <td className="px-3 py-3.5 font-mono">
                    {p.max_discount ? formatCurrency(p.max_discount) : '—'}
                  </td>
                  <td className="px-3 py-3.5 whitespace-nowrap font-mono text-[11px] text-slate-600">
                    {p.valid_from.slice(0, 10)} → {p.valid_until.slice(0, 10)}
                  </td>
                  <td className="px-3 py-3.5 font-medium">
                    {p.stackable ? 'Yes' : 'No'}
                  </td>
                  <td className="px-3 py-3.5 font-medium">
                    {p.clawback_on_partial_return ? 'Yes' : 'No'}
                  </td>
                  <td className="px-5 py-3.5">
                    <span
                      className={cn(
                        'rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase',
                        p.active
                          ? 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200'
                          : 'bg-rose-50 text-rose-700 ring-1 ring-rose-200',
                      )}
                    >
                      {p.active ? 'Active' : 'Expired'}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
