import { useState, useRef } from 'react'
import {
  FilePlus2,
  Sparkles,
  X,
  Zap,
  UploadCloud,
  FileText,
  CheckCircle2,
  AlertCircle,
  Loader2,
  ShieldCheck,
  Hash,
  Eye,
  Edit3,
} from 'lucide-react'
import { api } from '../../api/client'
import type {
  DocumentAnalysisResponse,
  EvidenceTemplate,
  EvidenceType,
} from '../../types'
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
  const [activeTab, setActiveTab] = useState<'upload' | 'presets' | 'manual'>('upload')

  // Upload state
  const [uploading, setUploading] = useState(false)
  const [dragOver, setDragOver] = useState(false)
  const [analysisResult, setAnalysisResult] = useState<DocumentAnalysisResponse | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  // Form fields
  const [evidenceType, setEvidenceType] = useState<EvidenceType>('MERCHANT_STATEMENT')
  const [title, setTitle] = useState('')
  const [sourceName, setSourceName] = useState('')
  const [submittedBy, setSubmittedBy] = useState('Alex Rivera (Analyst)')
  const [trustLevel, setTrustLevel] = useState<'LOW' | 'MEDIUM' | 'HIGH'>('HIGH')
  const [summary, setSummary] = useState('')
  const [error, setError] = useState('')

  const handleFileUpload = async (file: File) => {
    if (!file) return
    setError('')
    setUploading(true)
    try {
      const res = await api.uploadEvidenceFile(disputeId, file)
      setAnalysisResult(res)

      // Pre-fill editable fields with extracted data
      const ext = res.extracted_data
      setEvidenceType(ext.suggested_evidence_type)
      setTitle(ext.suggested_title)
      setSourceName(ext.suggested_source_name)
      setSummary(ext.summary)
      setTrustLevel(ext.confidence_score >= 85 ? 'HIGH' : 'MEDIUM')
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'File upload and analysis failed.')
    } finally {
      setUploading(false)
    }
  }

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault()
    setDragOver(false)
    const file = e.dataTransfer.files[0]
    if (file) void handleFileUpload(file)
  }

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

  const handleConfirmedAttachment = async (e: React.FormEvent) => {
    e.preventDefault()
    if (title.trim().length < 3 || sourceName.trim().length < 2 || summary.trim().length < 5) {
      setError('Please complete title, source name, and summary before attaching.')
      return
    }
    setError('')
    try {
      const structured: Record<string, unknown> = {}

      if (analysisResult) {
        structured.upload_id = analysisResult.upload_id
        structured.original_filename = analysisResult.original_filename
        structured.stored_filename = analysisResult.stored_filename
        structured.file_size_bytes = analysisResult.file_size_bytes
        structured.sha256_checksum = analysisResult.sha256_checksum
        structured.analyst_confirmed = true
        structured.confirmed_at = new Date().toISOString()
        structured.extracted_fields = analysisResult.extracted_data.fields
        if (analysisResult.extracted_data.transaction_id) {
          structured.transaction_id = analysisResult.extracted_data.transaction_id
        }
        if (analysisResult.extracted_data.tracking_number) {
          structured.tracking_number = analysisResult.extracted_data.tracking_number
        }
        if (analysisResult.extracted_data.delivery_confirmed) {
          structured.delivery_status = 'DELIVERED'
          structured.signature_captured = true
        }
        if (analysisResult.extracted_data.carrier_loss_confirmed) {
          structured.package_lost = true
        }
      } else {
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
      <div className="max-h-[92vh] w-full max-w-3xl overflow-y-auto rounded-2xl border border-slate-200 bg-white shadow-elevated">
        {/* Header */}
        <div className="flex items-start justify-between border-b border-slate-100 px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
              <FilePlus2 className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Attach Verified Evidence & Reassess Case
              </h2>
              <p className="text-xs text-slate-500">
                Dispute <span className="font-mono font-semibold text-slate-700">{disputeId}</span> — upload independent documents or select demo presets.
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

        {/* Tab Navigation */}
        <div className="flex border-b border-slate-200 bg-slate-50/80 px-6">
          <button
            type="button"
            onClick={() => setActiveTab('upload')}
            className={cn(
              'flex items-center gap-2 border-b-2 py-3 px-4 text-xs font-semibold transition',
              activeTab === 'upload'
                ? 'border-indigo-600 text-indigo-600 bg-white'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            )}
          >
            <UploadCloud className="h-4 w-4" />
            <span>Upload Document (PDF / Image)</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('presets')}
            className={cn(
              'flex items-center gap-2 border-b-2 py-3 px-4 text-xs font-semibold transition',
              activeTab === 'presets'
                ? 'border-indigo-600 text-indigo-600 bg-white'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            )}
          >
            <Zap className="h-4 w-4" />
            <span>Quick Demo Presets ({templates.length})</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('manual')}
            className={cn(
              'flex items-center gap-2 border-b-2 py-3 px-4 text-xs font-semibold transition',
              activeTab === 'manual'
                ? 'border-indigo-600 text-indigo-600 bg-white'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            )}
          >
            <Edit3 className="h-4 w-4" />
            <span>Manual Form</span>
          </button>
        </div>

        <div className="space-y-6 p-6">
          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-700">
              <AlertCircle className="h-4 w-4 shrink-0 text-rose-600 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {/* TAB 1: Document Upload & Analysis */}
          {activeTab === 'upload' && (
            <div className="space-y-5">
              {!analysisResult ? (
                /* Drag and drop zone */
                <div
                  onDragOver={(e) => {
                    e.preventDefault()
                    setDragOver(true)
                  }}
                  onDragLeave={() => setDragOver(false)}
                  onDrop={handleDrop}
                  className={cn(
                    'flex flex-col items-center justify-center rounded-2xl border-2 border-dashed p-8 text-center transition',
                    dragOver
                      ? 'border-indigo-500 bg-indigo-50/60'
                      : 'border-slate-300 bg-slate-50/50 hover:bg-slate-50'
                  )}
                >
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept=".pdf,.png,.jpg,.jpeg"
                    className="hidden"
                    onChange={(e) => {
                      const file = e.target.files?.[0]
                      if (file) void handleFileUpload(file)
                    }}
                  />
                  <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-100 text-indigo-600 mb-3 shadow-inner">
                    {uploading ? (
                      <Loader2 className="h-6 w-6 animate-spin" />
                    ) : (
                      <UploadCloud className="h-6 w-6" />
                    )}
                  </div>
                  <h3 className="text-sm font-semibold text-slate-900">
                    {uploading ? 'Parsing and analyzing document...' : 'Upload Evidence Document'}
                  </h3>
                  <p className="mt-1 text-xs text-slate-500 max-w-sm">
                    Drag and drop carrier PDFs, delivery receipts, settlement proofs, or photos (up to 5MB).
                  </p>
                  <div className="mt-4 flex items-center gap-3">
                    <button
                      type="button"
                      disabled={uploading}
                      onClick={() => fileInputRef.current?.click()}
                      className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50 transition"
                    >
                      {uploading ? 'Extracting Fields…' : 'Browse Files'}
                    </button>
                  </div>
                  <span className="mt-3 text-[10px] text-slate-400">
                    Supported: PDF, PNG, JPEG • Strict validation & SHA-256 checksumming
                  </span>
                </div>
              ) : (
                /* Document Analysis & Review Preview */
                <div className="space-y-4 rounded-xl border border-indigo-200 bg-indigo-50/20 p-5">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-indigo-100 pb-3">
                    <div className="flex items-center gap-2">
                      <FileText className="h-5 w-5 text-indigo-600" />
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-bold text-slate-900">
                            {analysisResult.original_filename}
                          </span>
                          <span className="rounded bg-indigo-100 px-1.5 py-0.2 text-[10px] font-mono font-semibold text-indigo-700">
                            {(analysisResult.file_size_bytes / 1024).toFixed(1)} KB
                          </span>
                        </div>
                        <div className="flex items-center gap-2 text-[10px] font-mono text-slate-500 mt-0.5">
                          <Hash className="h-2.5 w-2.5" />
                          <span>SHA256: {analysisResult.sha256_checksum.slice(0, 16)}...</span>
                        </div>
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-[10px] font-bold text-emerald-800">
                        <ShieldCheck className="h-3 w-3" />
                        {analysisResult.extracted_data.confidence_score}% Extracted Confidence
                      </span>
                      <button
                        type="button"
                        onClick={() => setAnalysisResult(null)}
                        className="rounded text-xs text-slate-500 hover:text-slate-800 underline ml-2"
                      >
                        Change File
                      </button>
                    </div>
                  </div>

                  {/* Extracted Structured Field Chips */}
                  {analysisResult.extracted_data.fields.length > 0 && (
                    <div className="space-y-1.5">
                      <span className="text-[10px] font-bold uppercase tracking-wider text-slate-500">
                        Auto-Extracted Independent Record Signals
                      </span>
                      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                        {analysisResult.extracted_data.fields.map((f, idx) => (
                          <div
                            key={idx}
                            className="rounded-lg border border-slate-200 bg-white p-2 text-xs shadow-xs"
                          >
                            <div className="flex items-center justify-between text-[10px] text-slate-500">
                              <span>{f.field_label}</span>
                              <CheckCircle2 className="h-2.5 w-2.5 text-emerald-600" />
                            </div>
                            <div className="font-mono font-bold text-slate-900 truncate mt-0.5">
                              {String(f.value)}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Raw snippet preview if available */}
                  {analysisResult.extracted_data.raw_text_snippet && (
                    <div className="rounded-lg bg-slate-900 p-2.5 font-mono text-[10px] text-slate-300">
                      <div className="text-[9px] uppercase tracking-wider text-slate-500 mb-1">
                        Text Stream Snippet
                      </div>
                      <div className="truncate">{analysisResult.extracted_data.raw_text_snippet}</div>
                    </div>
                  )}

                  {/* Review & Edit Form */}
                  <form onSubmit={handleConfirmedAttachment} className="space-y-4 pt-2">
                    <div className="rounded-md bg-amber-50 p-2.5 text-[11px] text-amber-800 border border-amber-200 flex items-center gap-1.5">
                      <Eye className="h-3.5 w-3.5 shrink-0 text-amber-600" />
                      <span>
                        <strong>Analyst Verification Gate:</strong> Review and verify the pre-filled fields below before attaching this artifact to the dispute.
                      </span>
                    </div>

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
                          <option value="HIGH">High (Verified 3rd-party / API / Carrier)</option>
                          <option value="MEDIUM">Medium (Corroborated Document)</option>
                          <option value="LOW">Low (Unverified claim artifact)</option>
                        </select>
                      </label>
                    </div>

                    <label className="block">
                      <span className="text-xs font-medium text-slate-700">Artifact Title</span>
                      <input
                        type="text"
                        value={title}
                        onChange={(e) => setTitle(e.target.value)}
                        className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                      />
                    </label>

                    <div className="grid gap-4 sm:grid-cols-2">
                      <label className="block">
                        <span className="text-xs font-medium text-slate-700">Source System / Carrier</span>
                        <input
                          type="text"
                          value={sourceName}
                          onChange={(e) => setSourceName(e.target.value)}
                          className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                        />
                      </label>
                      <label className="block">
                        <span className="text-xs font-medium text-slate-700">Reviewing Analyst</span>
                        <input
                          type="text"
                          value={submittedBy}
                          onChange={(e) => setSubmittedBy(e.target.value)}
                          className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
                        />
                      </label>
                    </div>

                    <label className="block">
                      <span className="text-xs font-medium text-slate-700">Verified Evidence Summary</span>
                      <textarea
                        rows={3}
                        value={summary}
                        onChange={(e) => setSummary(e.target.value)}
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
                        className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:opacity-50"
                      >
                        <Sparkles className="h-3.5 w-3.5" />
                        {submitting ? 'Reassessing Case…' : 'Confirm Verified Fields & Attach'}
                      </button>
                    </div>
                  </form>
                </div>
              )}
            </div>
          )}

          {/* TAB 2: Quick Demo Presets */}
          {activeTab === 'presets' && templates.length > 0 && (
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

          {/* TAB 3: Manual Form */}
          {activeTab === 'manual' && (
            <form onSubmit={handleConfirmedAttachment} className="space-y-4">
              <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                Submit Custom Evidence Record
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
                  className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:opacity-50"
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  {submitting ? 'Reassessing Case…' : 'Attach & Re-Investigate'}
                </button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  )
}
