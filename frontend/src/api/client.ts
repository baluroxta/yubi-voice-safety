import {
  AnalyticsSummary,
  AuditLog,
  AuditVerifyResult,
  BatchResult,
  Evaluation,
  Policy,
} from "../types";

const API_BASE = "/api/v1";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers || {}),
    },
    ...init,
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      detail = data.detail || JSON.stringify(data);
    } catch {
      detail = await res.text();
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getHealth: () => fetch("/health").then((r) => r.json()),

  evaluateSingle: (payload: Record<string, unknown>) =>
    request<Evaluation>("/evaluations", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  evaluateBatchFile: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<BatchResult>("/evaluations/batch/upload", {
      method: "POST",
      body: form,
    });
  },

  listEvaluations: (params?: {
    compliance_status?: string;
    severity?: string;
    review_status?: string;
    search?: string;
    limit?: number;
    offset?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params?.compliance_status) qs.set("compliance_status", params.compliance_status);
    if (params?.severity) qs.set("severity", params.severity);
    if (params?.review_status) qs.set("review_status", params.review_status);
    if (params?.search) qs.set("search", params.search);
    if (params?.limit) qs.set("limit", String(params.limit));
    if (params?.offset) qs.set("offset", String(params.offset));
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<{ total: number; items: Evaluation[] }>(`/evaluations${suffix}`);
  },

  getEvaluation: (id: string) => request<Evaluation>(`/evaluations/${encodeURIComponent(id)}`),

  listPolicies: (params?: { category?: string; severity?: string }) => {
    const qs = new URLSearchParams();
    if (params?.category) qs.set("category", params.category);
    if (params?.severity) qs.set("severity", params.severity);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<Policy[]>(`/policies${suffix}`);
  },

  createPolicy: (payload: Record<string, unknown>) =>
    request<Policy>("/policies", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updatePolicy: (id: string, payload: Record<string, unknown>) =>
    request<Policy>(`/policies/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  getReviewQueue: (reviewStatus?: string) => {
    const qs = reviewStatus ? `?review_status=${encodeURIComponent(reviewStatus)}` : "";
    return request<Evaluation[]>(`/reviews/queue${qs}`);
  },

  submitReview: (
    evaluationId: string,
    payload: { reviewer_id: string; decision: string; rationale: string }
  ) =>
    request<Evaluation>(`/reviews/${encodeURIComponent(evaluationId)}/decisions`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getAnalyticsSummary: (params?: {
    compliance_status?: string;
    severity?: string;
    review_status?: string;
  }) => {
    const qs = new URLSearchParams();
    if (params?.compliance_status) qs.set("compliance_status", params.compliance_status);
    if (params?.severity) qs.set("severity", params.severity);
    if (params?.review_status) qs.set("review_status", params.review_status);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<AnalyticsSummary>(`/analytics/summary${suffix}`);
  },

  getExportUrl: (format: "csv" | "json", params?: { compliance_status?: string; severity?: string }) => {
    const qs = new URLSearchParams({ format });
    if (params?.compliance_status) qs.set("compliance_status", params.compliance_status);
    if (params?.severity) qs.set("severity", params.severity);
    return `${API_BASE}/analytics/export?${qs.toString()}`;
  },

  listAuditLogs: (params?: { event_type?: string; entity_id?: string }) => {
    const qs = new URLSearchParams();
    if (params?.event_type) qs.set("event_type", params.event_type);
    if (params?.entity_id) qs.set("entity_id", params.entity_id);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return request<AuditLog[]>(`/audit/logs${suffix}`);
  },

  verifyAuditChain: () => request<AuditVerifyResult>("/audit/verify"),
};
