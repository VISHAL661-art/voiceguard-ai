export type SeverityLevel = 'critical' | 'high' | 'medium' | 'low';
export type OverallStatus = 'compliant' | 'non_compliant' | 'requires_review' | 'failed';
export type RiskCategory = 'low' | 'moderate' | 'high' | 'critical';
export type ReviewDecision = 'approved' | 'rejected' | 'escalated' | 'needs_clarification';

export interface CallSummary {
  call_id: string;
  agent_id: string;
  customer_id: string;
  call_timestamp: string;
  evaluation_status: string;
  source_format: string;
  risk_score: number | null;
  risk_category: string | null;
  overall_status: string | null;
  violation_count: number;
  requires_human_review: boolean;
  created_at: string;
}

export interface PaginatedCalls {
  items: CallSummary[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface Violation {
  id?: number;
  policy_id: string;
  category: string;
  severity: SeverityLevel;
  evidence: string;
  explanation: string;
  confidence: number;
  detection_layer: string;
  recommended_action: string;
}

export interface HumanReview {
  review_id: string;
  evaluation_id: string;
  call_id: string;
  reviewer_name: string;
  decision: ReviewDecision;
  comments: string;
  original_status: string;
  original_risk_score: number;
  reviewed_at: string;
}

export interface Evaluation {
  evaluation_id: string;
  call_id: string;
  overall_status: OverallStatus;
  risk_score: number;
  risk_category: RiskCategory;
  evaluation_source: string;
  model_name: string | null;
  summary: string;
  requires_human_review: boolean;
  latency_ms: number;
  rule_latency_ms: number;
  llm_latency_ms: number;
  invariant_passed: boolean;
  invariant_notes: string[];
  error_message: string | null;
  evaluated_at: string;
  violations: Violation[];
  human_reviews: HumanReview[];
}

export interface CallDetail {
  call_id: string;
  agent_id: string;
  agent_name: string | null;
  agent_department: string | null;
  customer_id: string;
  call_timestamp: string;
  transcript_text: string;
  transcript_turns: Array<{ speaker: string; text: string; timestamp?: string }>;
  call_metadata: Record<string, unknown>;
  source_format: string;
  evaluation_status: string;
  created_at: string;
  evaluation: Evaluation | null;
}

export interface Policy {
  policy_id: string;
  name: string;
  description: string;
  category: string;
  severity: SeverityLevel;
  rule_definition: Record<string, unknown>;
  enabled: boolean;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface AnalyticsOverview {
  total_calls: number;
  evaluated_calls: number;
  pending_calls: number;
  failed_calls: number;
  compliant_calls: number;
  non_compliant_calls: number;
  requires_review_calls: number;
  critical_violations: number;
  pending_human_reviews: number;
  average_risk_score: number;
  compliance_percentage: number;
  total_violations: number;
}

export interface ViolationAnalytics {
  by_category: Array<{ category: string; count: number }>;
  by_severity: Array<{ severity: string; count: number }>;
  risk_distribution: Array<{ bucket: string; count: number }>;
}

export interface AgentStat {
  agent_id: string;
  agent_name: string;
  total_calls: number;
  non_compliant_calls: number;
  total_violations: number;
  critical_violations: number;
  average_risk_score: number;
}

export interface TrendPoint {
  date: string;
  total_calls: number;
  compliant_calls: number;
  non_compliant_calls: number;
  average_risk_score: number;
  violation_count: number;
}

export interface SystemStatus {
  status: string;
  app_name: string;
  version: string;
  database_connected: boolean;
  evaluation_mode: string;
  gemini_configured: boolean;
  gemini_model: string;
  total_calls: number;
  total_evaluations: number;
  pending_calls: number;
  failed_evaluations: number;
  average_latency_ms: number;
  active_policies: number;
  batch_size: number;
  max_concurrency: number;
  uptime_seconds: number;
}

export interface CallUploadResponse {
  ingested_count: number;
  duplicate_count: number;
  rejected_count: number;
  ingested_call_ids: string[];
  duplicates: string[];
  errors: Array<{ index: string; call_id: string; error: string }>;
}

export interface BatchEvaluateResponse {
  requested_count: number;
  evaluated_count: number;
  skipped_duplicates: number;
  failed_count: number;
  evaluation_ids: string[];
  failures: Array<{ call_id: string; error: string }>;
  duration_ms: number;
}
