export interface Turn {
  turn_index: number;
  speaker: "agent" | "customer" | "system";
  text: string;
  timestamp?: string | null;
}

export interface Violation {
  id: string;
  policy_id: string;
  policy_name: string;
  category: string;
  severity: "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";
  finding_type: "CONFIRMED_VIOLATION" | "POTENTIAL_VIOLATION" | "NEEDS_HUMAN_REVIEW";
  detection_source: "DETERMINISTIC" | "LLM_ASSISTED";
  confidence: number;
  turn_index: number;
  speaker: string;
  excerpt: string;
  explanation: string;
  matched_condition: string;
  created_at: string;
}

export interface ReviewDecision {
  id: string;
  evaluation_id: string;
  reviewer_id: string;
  decision: "APPROVE_FINDING" | "REJECT_FALSE_POSITIVE" | "ESCALATE";
  rationale: string;
  previous_review_status: string;
  new_review_status: string;
  preserved_compliance_status: string;
  preserved_risk_score: number;
  created_at: string;
}

export interface Evaluation {
  id: string;
  call_id: string;
  idempotency_key: string;
  transcript_hash: string;
  agent_id: string | null;
  channel: string;
  call_timestamp: string | null;
  raw_transcript_json: Turn[];
  turn_count: number;
  status: string;
  error_message: string | null;
  compliance_status:
    | "COMPLIANT"
    | "POTENTIAL_VIOLATION"
    | "NEEDS_HUMAN_REVIEW"
    | "NON_COMPLIANT"
    | "FAILED";
  risk_score: number;
  highest_severity: "NONE" | "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
  violation_count: number;
  confirmed_violation_count: number;
  potential_violation_count: number;
  llm_status: string;
  llm_notes: string | null;
  latency_ms: number;
  ruleset_version: string;
  review_status:
    | "NOT_REQUIRED"
    | "PENDING_REVIEW"
    | "APPROVED_FINDING"
    | "REJECTED_FALSE_POSITIVE"
    | "ESCALATED";
  batch_id: string | null;
  evaluated_at: string;
  idempotent_replay: boolean;
  violations: Violation[];
  reviews: ReviewDecision[];
}

export interface Policy {
  id: string;
  name: string;
  category: string;
  description: string;
  severity: "CRITICAL" | "HIGH" | "MEDIUM" | "LOW";
  detection_conditions: Record<string, unknown>;
  enabled: boolean;
  is_system: boolean;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface AuditLog {
  id: number;
  event_id: string;
  timestamp: string;
  event_type: string;
  actor: string;
  entity_type: string;
  entity_id: string;
  details_json: Record<string, unknown>;
  prev_hash: string;
  entry_hash: string;
}

export interface AuditVerifyResult {
  valid: boolean;
  total_records: number;
  head_hash?: string;
  broken_at_id?: number;
  reason?: string;
}

export interface AnalyticsSummary {
  total_evaluations: number;
  compliant_conversations: number;
  flagged_conversations: number;
  pending_review_count: number;
  compliance_percentage: number;
  average_risk_score: number;
  total_violations: number;
  status_breakdown: Record<string, number>;
  violations_by_severity: { severity: string; count: number }[];
  policy_distribution: {
    policy_id: string;
    policy_name: string;
    category: string;
    severity: string;
    count: number;
  }[];
  latency_metrics: {
    avg_ms: number;
    p50_ms: number;
    p95_ms: number;
    p99_ms: number;
    max_ms: number;
  };
  trends: {
    date: string;
    total: number;
    compliant: number;
    flagged: number;
    compliance_rate: number;
    avg_risk_score: number;
  }[];
}

export interface BatchResult {
  batch_id: string;
  source_format: string;
  filename: string | null;
  total_items: number;
  succeeded_items: number;
  replayed_items: number;
  failed_items: number;
  results: {
    index: number;
    call_id: string | null;
    status: "COMPLETED" | "REPLAYED" | "FAILED";
    evaluation_id: string | null;
    compliance_status: string | null;
    risk_score: number | null;
    error: string | null;
  }[];
}

export type PageKey =
  | "overview"
  | "upload"
  | "evaluations"
  | "detail"
  | "policies"
  | "review"
  | "audit"
  | "analytics";
