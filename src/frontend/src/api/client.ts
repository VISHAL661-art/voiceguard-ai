import type {
  AgentStat,
  AnalyticsOverview,
  BatchEvaluateResponse,
  CallDetail,
  CallUploadResponse,
  Evaluation,
  HumanReview,
  PaginatedCalls,
  Policy,
  ReviewDecision,
  SeverityLevel,
  SystemStatus,
  TrendPoint,
  ViolationAnalytics,
} from '../types';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const url = path.startsWith('/health') ? path : `${API_BASE}${path}`;
  const res = await fetch(url, options);
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (typeof errBody.detail === 'string') {
        message = errBody.detail;
      } else if (Array.isArray(errBody.detail)) {
        message = errBody.detail.map((d: { msg?: string }) => d.msg || JSON.stringify(d)).join('; ');
      } else if (errBody.error) {
        message = String(errBody.error);
      }
    } catch {
      // ignore json parse failure
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getOverview: () => request<AnalyticsOverview>('/analytics/overview'),
  getViolationAnalytics: () => request<ViolationAnalytics>('/analytics/violations'),
  getAgentAnalytics: () => request<AgentStat[]>('/analytics/agents'),
  getTrends: () => request<TrendPoint[]>('/analytics/trends'),

  getCalls: (params: Record<string, string | number | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '') qs.set(k, String(v));
    });
    return request<PaginatedCalls>(`/calls?${qs.toString()}`);
  },
  getCallDetail: (callId: string) => request<CallDetail>(`/calls/${encodeURIComponent(callId)}`),
  deleteCall: (callId: string) =>
    request<{ status: string }>(`/calls/${encodeURIComponent(callId)}`, { method: 'DELETE' }),
  uploadCallsFile: (file: File) => {
    const form = new FormData();
    form.append('file', file);
    return request<CallUploadResponse>('/calls/upload', { method: 'POST', body: form });
  },
  uploadCallsJson: (jsonText: string) =>
    request<CallUploadResponse>('/calls/upload', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: jsonText,
    }),

  runEvaluation: (callId: string, force = false) =>
    request<Evaluation>(
      `/evaluations/run/${encodeURIComponent(callId)}?force_reevaluate=${force}`,
      { method: 'POST' }
    ),
  runBatchEvaluation: (payload: {
    call_ids?: string[];
    only_pending?: boolean;
    force_reevaluate?: boolean;
    batch_size?: number;
  }) =>
    request<BatchEvaluateResponse>('/evaluations/batch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  getPolicies: () => request<Policy[]>('/policies'),
  createPolicy: (payload: {
    policy_id: string;
    name: string;
    description: string;
    category: string;
    severity: SeverityLevel;
    rule_definition: Record<string, unknown>;
    enabled: boolean;
  }) =>
    request<Policy>('/policies', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  updatePolicy: (
    policyId: string,
    payload: Partial<{
      name: string;
      description: string;
      category: string;
      severity: SeverityLevel;
      rule_definition: Record<string, unknown>;
      enabled: boolean;
    }>
  ) =>
    request<Policy>(`/policies/${encodeURIComponent(policyId)}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  getPendingReviews: () => request<Evaluation[]>('/reviews/pending'),
  getReviewHistory: () => request<HumanReview[]>('/reviews/history'),
  submitReview: (
    evaluationId: string,
    payload: { reviewer_name: string; decision: ReviewDecision; comments: string }
  ) =>
    request<HumanReview>(`/reviews/${encodeURIComponent(evaluationId)}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  getSystemStatus: () => request<SystemStatus>('/system/status'),
};
