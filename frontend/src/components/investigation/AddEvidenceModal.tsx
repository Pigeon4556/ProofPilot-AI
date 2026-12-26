import { useState } from 'react'
import { FilePlus2, Sparkles, X, Zap } from 'lucide-react'
import type { EvidenceTemplate, EvidenceType } from '../../types'
import { cn } from '../../lib/format'

interface AddEvidenceModalProps {
  disputeId: string
  templates: EvidenceTemplate[]
  submitting: boolean
  onClose: () => void
  onSubmit: (payload: {
    evidence_type: EvidenceType
    title: string
    source_name: string
    submitted_by: string
    summary: string
    structured_data: Record<string, unknown>
    trust_level: 'LOW' | 'MEDIUM' | 'HIGH'
  }) => Promise<void>
}

const EVIDENCE_TYPES: { value: EvidenceType; label: string }[] = [
  { value: 'DELIVERY_PROOF', label: 'Signed Delivery Proof' },
  { value: 'CARRIER_LOSS_NOTICE', label: 'Carrier Loss Notice' },
  { value: 'BANK_SETTLEMENT_PROOF', label: 'Bank Settlement / Auth Void' },
  { value: 'MERCHANT_STATEMENT', label: 'Merchant Engineering Statement' },
  { value: 'CORRECTED_RECEIPT', label: 'Corrected Receipt / Invoice' },
  { value: 'PROMO_ADDENDUM', label: 'Promo Terms Addendum' },
  { value: 'FRAUD_INTEL_REPORT', label: 'Fraud Intelligence Report' },
]

export function AddEvidenceModal({
  disputeId,
  templates,
  submitting,
  onClose,
  onSubmit,
}: AddEvidenceModalProps) {
  const [evidenceType, setEvidenceType] = useState<EvidenceType>('MERCHANT_STATEMENT')
  const [title, setTitle] = useState('')
  const [sourceName, setSourceName] = useState('')
  const [submittedBy, setSubmittedBy] = useState('Operations Analyst')
  const [trustLevel, setTrustLevel] = useState<'LOW' | 'MEDIUM' | 'HIGH'>('HIGH')
  const [summary, setSummary] = useState('')
  const [error, setError] = useState('')

  const handleTemplate = async (tpl: EvidenceTemplate) => {
    setError('')
    try {
      await onSubmit({
        evidence_type: tpl.evidence_type,
        title: tpl.title,
        source_name: tpl.source_name,
        submitted_by: tpl.submitted_by,
        summary: tpl.summary,
        structured_data: tpl.structured_data,
        trust_level: tpl.trust_level,
      })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to attach evidence')
    }
  }

  const handleCustomSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (title.trim().length < 3 || sourceName.trim().length < 2 || summary.trim().length < 5) {
      setError('Please complete title, source name, and summary.')
      return
    }
    setError('')
    try {
      const structured: Record<string, unknown> = {}
      if (evidenceType === 'DELIVERY_PROOF') {
        structured.delivery_status = 'DELIVERED'
        structured.signature_captured = true
      } else if (evidenceType === 'CARRIER_LOSS_NOTICE') {
        structured.package_lost = true
      } else if (evidenceType === 'BANK_SETTLEMENT_PROOF') {
        structured.auth_hold_released = true
      } else if (evidenceType === 'MERCHANT_STATEMENT') {
        structured.merchant_acknowledges_error = true
      } else if (evidenceType === 'FRAUD_INTEL_REPORT') {
        structured.consortium_risk_level = 'CRITICAL'
        structured.linked_altered_receipt_claims = 2
      }
      await onSubmit({
        evidence_type: evidenceType,
        title: title.trim(),
        source_name: sourceName.trim(),
        submitted_by: submittedBy.trim() || 'Operations Analyst',
        summary: summary.trim(),
        structured_data: structured,
        trust_level: trustLevel,
      })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to attach evidence')
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-sm">
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-slate-200 bg-white shadow-elevated">
        <div className="flex items-start justify-between border-b border-slate-100 px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
              <FilePlus2 className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Attach New Evidence & Reassess
              </h2>
              <p className="text-xs text-slate-500">
                Case <span className="font-mono font-semibold text-slate-700">{disputeId}</span> — adding evidence immediately triggers a new versioned investigation with Before/After diff.
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="space-y-6 p-6">
          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-700">
              {error}
            </div>
          )}

          {/* Quick demo presets */}
          {templates.length > 0 && (
            <div className="space-y-3">
              <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-indigo-600">
                <Zap className="h-3.5 w-3.5" />
                One-Click Live Demo Evidence
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                {templates.map((tpl) => (
                  <button
                    key={tpl.template_id}
                    type="button"
                    disabled={submitting}
                    onClick={() => handleTemplate(tpl)}
                    className="group flex flex-col justify-between rounded-xl border border-indigo-200/80 bg-indigo-50/40 p-4 text-left transition hover:border-indigo-400 hover:bg-indigo-50 disabled:opacity-50"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-slate-900 group-hover:text-indigo-900">
                          {tpl.label}
                        </span>
                        <span className="rounded bg-white px-1.5 py-0.5 font-mono text-[10px] font-medium text-indigo-700 ring-1 ring-indigo-200">
                          {tpl.trust_level}
                        </span>
                      </div>
                      <p className="mt-1.5 text-[11px] leading-relaxed text-slate-600">
                        {tpl.description}
                      </p>
                    </div>
                    <div className="mt-3 flex items-start gap-1.5 rounded-lg bg-white/80 px-2.5 py-1.5 text-[11px] font-medium text-indigo-700 ring-1 ring-indigo-100">
                      <Sparkles className="mt-0.5 h-3 w-3 shrink-0" />
                      <span>{tpl.impact_preview}</span>
                    </div>
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Custom evidence form */}
          <form onSubmit={handleCustomSubmit} className="space-y-4 border-t border-slate-100 pt-5">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Or Submit Custom Evidence Artifact
            </p>
            <div className="grid gap-4 sm:grid-cols-2">
              <label className="block">
                <span className="text-xs font-medium text-slate-700">Evidence Type</span>
                <select
                  value={evidenceType}
                  onChange={(e) => setEvidenceType(e.target.value as EvidenceType)}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                >
                  {EVIDENCE_TYPES.map((t) => (
                    <option key={t.value} value={t.value}>
                      {t.label}
                    </option>
                  ))}
                </select>
              </label>

              <label className="block">
                <span className="text-xs font-medium text-slate-700">Trust Level</span>
                <select
                  value={trustLevel}
                  onChange={(e) => setTrustLevel(e.target.value as 'LOW' | 'MEDIUM' | 'HIGH')}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                >
                  <option value="HIGH">High (Verified 3rd-party / API)</option>
                  <option value="MEDIUM">Medium (Corroborated record)</option>
                  <option value="LOW">Low (Unverified upload)</option>
                </select>
              </label>
            </div>

            <label className="block">
              <span className="text-xs font-medium text-slate-700">Artifact Title</span>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Carrier Signature Receipt #8849201"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
            </label>

            <div className="grid gap-4 sm:grid-cols-2">
              <label className="block">
                <span className="text-xs font-medium text-slate-700">Source System</span>
                <input
                  type="text"
                  value={sourceName}
                  onChange={(e) => setSourceName(e.target.value)}
                  placeholder="e.g., SwiftDrop Carrier Feed"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                />
              </label>
              <label className="block">
                <span className="text-xs font-medium text-slate-700">Submitted By</span>
                <input
                  type="text"
                  value={submittedBy}
                  onChange={(e) => setSubmittedBy(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                />
              </label>
            </div>

            <label className="block">
              <span className="text-xs font-medium text-slate-700">Evidence Summary</span>
              <textarea
                rows={3}
                value={summary}
                onChange={(e) => setSummary(e.target.value)}
                placeholder="Describe what this independent evidence proves or contradicts…"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
            </label>

            <div className="flex items-center justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={onClose}
                className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={submitting}
                className={cn(
                  'inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:opacity-50',
                )}
              >
                <Sparkles className="h-3.5 w-3.5" />
                {submitting ? 'Reassessing Case…' : 'Attach & Re-Investigate'}
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  )
}
