import type {
  DashboardSummaryResponse,
  DisputeDetailResponse,
  DisputeRecord,
  DisputeStatus,
  DisputeType,
  EvidenceItem,
  EvidenceType,
  HumanApprovalRecord,
  HumanDecisionType,
  InvestigationRun,
  AuditLogEntry,
  RecommendationAction,
  SourcesResponse,
} from '../types'

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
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

  resetDemo: () => request<{ status: string; disputes: number }>('/api/system/reset', { method: 'POST' }),
}
