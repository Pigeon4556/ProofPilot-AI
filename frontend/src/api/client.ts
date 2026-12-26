import type {
  AssistantChatRequest,
  AssistantChatResponse,
  DashboardSummaryResponse,
  DisputeDetailResponse,
  DisputeRecord,
  DisputeStatus,
  DisputeTimelineResponse,
  DisputeType,
  DocumentAnalysisResponse,
  EvidenceItem,
  EvidenceType,
  HumanApprovalRecord,
  HumanDecisionType,
  InvestigationRun,
  AuditLogEntry,
  FraudIntelligenceOverviewResponse,
  FraudSignal,
  FraudSignalType,
  RecommendationAction,
  RelatedDisputesResponse,
  SignalReviewStatus,
  SourcesResponse,
  UpdateSignalStatusRequest,
  VersionComparisonResponse,
} from '../types'

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '')

export function buildUrl(path: string): string {
  const cleanPath = path.startsWith('/') ? path : `/${path}`
  return API_BASE_URL ? `${API_BASE_URL}${cleanPath}` : cleanPath
}

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(buildUrl(url), {
    headers: { 'Content-Type': 'application/json', ...(options?.headers ?? {}) },
    ...options,
  })
  if (!res.ok) {
    const text = await res.text()
    throw new Error(text || `Request failed with status ${res.status}`)
  }
  return res.json() as Promise<T>
}

export const api = {
  getDashboard: () => request<DashboardSummaryResponse>('/api/dashboard'),

  getDisputes: (params?: { status?: DisputeStatus | ''; dispute_type?: DisputeType | ''; search?: string }) => {
    const qs = new URLSearchParams()
    if (params?.status) qs.set('status', params.status)
    if (params?.dispute_type) qs.set('dispute_type', params.dispute_type)
    if (params?.search) qs.set('search', params.search)
    const suffix = qs.toString() ? `?${qs.toString()}` : ''
    return request<DisputeRecord[]>(`/api/disputes${suffix}`)
  },

  getDisputeDetail: (id: string) => request<DisputeDetailResponse>(`/api/disputes/${id}`),

  reinvestigate: (id: string) =>
    request<InvestigationRun>(`/api/disputes/${id}/investigate`, { method: 'POST' }),

  addEvidence: (
    id: string,
    payload: {
      evidence_type: EvidenceType
      title: string
      source_name: string
      submitted_by: string
      summary: string
      structured_data: Record<string, unknown>
      trust_level: 'LOW' | 'MEDIUM' | 'HIGH'
      auto_reinvestigate?: boolean
    },
  ) =>
    request<{ evidence: EvidenceItem; investigation: InvestigationRun | null }>(
      `/api/disputes/${id}/evidence`,
      {
        method: 'POST',
        body: JSON.stringify({ ...payload, auto_reinvestigate: payload.auto_reinvestigate ?? true }),
      },
    ),

  submitApproval: (
    id: string,
    payload: {
      decision: HumanDecisionType
      final_action?: RecommendationAction
      final_amount?: number
      reviewer_name: string
      reviewer_role: string
      note: string
    },
  ) =>
    request<HumanApprovalRecord>(`/api/disputes/${id}/approve`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getAuditLogs: (params?: { dispute_id?: string; event_type?: string }) => {
    const qs = new URLSearchParams()
    if (params?.dispute_id) qs.set('dispute_id', params.dispute_id)
    if (params?.event_type) qs.set('event_type', params.event_type)
    const suffix = qs.toString() ? `?${qs.toString()}` : ''
    return request<AuditLogEntry[]>(`/api/audit${suffix}`)
  },

  getSources: () => request<SourcesResponse>('/api/sources'),

  askAnalyst: (disputeId: string, payload: AssistantChatRequest) =>
    request<AssistantChatResponse>(`/api/disputes/${disputeId}/assistant/chat`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  uploadEvidenceFile: async (disputeId: string, file: File): Promise<DocumentAnalysisResponse> => {
    const formData = new FormData()
    formData.append('file', file)
    const res = await fetch(buildUrl(`/api/disputes/${disputeId}/upload-evidence`), {
      method: 'POST',
      body: formData,
    })
    if (!res.ok) {
      const text = await res.text()
      try {
        const parsed = JSON.parse(text)
        throw new Error(parsed.detail || text)
      } catch {
        throw new Error(text || `Upload failed with status ${res.status}`)
      }
    }
    return res.json() as Promise<DocumentAnalysisResponse>
  },

  getTimeline: (disputeId: string) =>
    request<DisputeTimelineResponse>(`/api/disputes/${disputeId}/timeline`),

  compareVersions: (disputeId: string, v1: number, v2: number) =>
    request<VersionComparisonResponse>(
      `/api/disputes/${disputeId}/investigations/compare?v1=${v1}&v2=${v2}`,
    ),

  downloadReportPdf: async (disputeId: string): Promise<void> => {
    const res = await fetch(buildUrl(`/api/disputes/${disputeId}/report/pdf`))
    if (!res.ok) {
      const text = await res.text()
      try {
        const parsed = JSON.parse(text)
        throw new Error(parsed.detail || text)
      } catch {
        throw new Error(text || `Failed to download PDF (${res.status})`)
      }
    }
    const blob = await res.blob()
    const url = window.URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `proofpilot_investigation_${disputeId}.pdf`
    document.body.appendChild(a)
    a.click()
    window.URL.revokeObjectURL(url)
    document.body.removeChild(a)
  },

  getFraudOverview: () => request<FraudIntelligenceOverviewResponse>('/api/fraud-intelligence/overview'),

  getFraudSignals: (params?: {
    signal_type?: FraudSignalType | ''
    severity?: string
    review_status?: SignalReviewStatus | ''
    dispute_id?: string
  }) => {
    const qs = new URLSearchParams()
    if (params?.signal_type) qs.set('signal_type', params.signal_type)
    if (params?.severity) qs.set('severity', params.severity)
    if (params?.review_status) qs.set('review_status', params.review_status)
    if (params?.dispute_id) qs.set('dispute_id', params.dispute_id)
    const suffix = qs.toString() ? `?${qs.toString()}` : ''
    return request<FraudSignal[]>(`/api/fraud-intelligence/signals${suffix}`)
  },

  getRelatedDisputes: (disputeId: string) =>
    request<RelatedDisputesResponse>(`/api/fraud-intelligence/disputes/${disputeId}/related`),

  updateSignalStatus: (signalId: string, payload: UpdateSignalStatusRequest) =>
    request<FraudSignal>(`/api/fraud-intelligence/signals/${signalId}/status`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  resetDemo: () => request<{ status: string; disputes: number }>('/api/system/reset', { method: 'POST' }),
}
