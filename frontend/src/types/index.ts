export interface User {
  id: string
  email: string
  username: string
  full_name: string | null
  role: 'ADMIN' | 'COMPLIANCE_ANALYST' | 'VIEWER'
  is_active: boolean
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
}

export type CallStatus = 'RECEIVED' | 'QUEUED' | 'PROCESSING' | 'COMPLETED' | 'FAILED' | 'REQUIRES_REVIEW'
export type AuditStatus = 'PENDING' | 'RUNNING' | 'COMPLETED' | 'FAILED' | 'UNCERTAIN'
export type Severity = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'
export type RiskBand = 'SAFE' | 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'
export type AlertStatus = 'OPEN' | 'ACKNOWLEDGED' | 'INVESTIGATING' | 'RESOLVED' | 'CLOSED'
export type AlertType = 'CRITICAL_VIOLATION' | 'HIGH_RISK_CALL' | 'REPEATED_VIOLATION' | 'VIOLATION_SPIKE' | 'PROCESSING_FAILURE' | 'SYSTEM_HEALTH'
export type PolicyCategory = 'PRIVACY_CONFIDENTIALITY' | 'UNAUTHORIZED_COMMITMENTS' | 'MISLEADING_INFORMATION' | 'HARMFUL_RESPONSES' | 'CONSENT_VERIFICATION' | 'GENERAL_VIOLATIONS'
export type FeedbackLabel = 'CORRECT_DETECTION' | 'FALSE_POSITIVE' | 'MISSED_VIOLATION' | 'UNCERTAIN' | 'REQUIRES_POLICY_CLARIFICATION'
export type DetectionMethod = 'DETERMINISTIC' | 'PATTERN_MATCH' | 'NLP_CLASSIFIER' | 'CONTEXTUAL_ANALYSIS' | 'LLM_SEMANTIC' | 'COMPOSITE'

export interface Call {
  id: string
  call_id: string
  agent_id: string
  call_timestamp: string
  status: CallStatus
  language: string
  duration_seconds: number | null
  created_at: string
}

export interface ConversationMessage {
  id: string
  sequence_number: number
  speaker: string
  content: string
  has_pii: boolean
  timestamp_offset_ms: number | null
}

export interface EvidenceRecord {
  sequence_number: number
  speaker: string
  exact_content: string
  matched_pattern: string | null
  context_before: string | null
  context_after: string | null
}

export interface Violation {
  id: string
  policy_code: string | null
  policy_name: string | null
  severity: Severity
  confidence: number
  is_confirmed: boolean
  is_uncertain: boolean
  explanation: string
  recommended_action: string | null
  source_message_sequence: number | null
  source_speaker: string | null
  detection_method: DetectionMethod
  evidence: EvidenceRecord[]
}

export interface AuditResult {
  id: string
  job_id: string
  call_id: string
  status: AuditStatus
  risk_score: number
  risk_band: RiskBand
  has_critical_violation: boolean
  violation_count: number
  is_uncertain: boolean
  summary: string | null
  score_breakdown: ScoreBreakdown
  scoring_version: string
  violations: Violation[]
  feedback?: ReviewerFeedback[]
  created_at: string
}

export interface ScoreBreakdown {
  score: number
  band: string
  has_critical_violation: boolean
  is_uncertain: boolean
  scoring_version: string
  contributions: ScoreContribution[]
  final_calculation: string
  error?: string
}

export interface ScoreContribution {
  policy_code: string
  severity: Severity
  weight: number
  confidence: number
  multiplier: number
  contribution: number
  explanation: string
}

export interface CallDetail extends Call {
  source: string | null
  messages: ConversationMessage[]
  audit_result: AuditResult | null
}

export interface Alert {
  id: string
  alert_type: AlertType
  severity: Severity
  status: AlertStatus
  title: string
  description: string
  call_id: string | null
  agent_id: string | null
  acknowledged_by: string | null
  acknowledged_at: string | null
  assigned_to: string | null
  resolved_by: string | null
  resolved_at: string | null
  metadata: Record<string, unknown>
  notes?: AlertNote[]
  created_at: string
}

export interface AlertNote {
  id: string
  content: string
  author: string | null
  created_at: string
}

export interface Policy {
  id: string
  policy_code: string
  name: string
  description: string
  category: PolicyCategory
  severity: Severity
  is_active: boolean
  current_version: number
  effective_date: string
  created_at: string
  detection_config?: Record<string, unknown>
  versions?: PolicyVersionRecord[]
}

export interface PolicyVersionRecord {
  version_number: number
  change_summary: string | null
  created_by: string
  created_at: string
}

export interface ReviewerFeedback {
  id: string
  label: FeedbackLabel
  notes: string | null
  created_at: string
}

export interface OverviewStats {
  total_calls: number
  calls_audited: number
  safe_calls: number
  flagged_calls: number
  critical_incidents: number
  pending_audits: number
  failed_jobs: number
  average_risk_score: number
  audit_completion_rate: number
  open_alerts: number
}

export interface CallVolumePoint {
  date: string
  total: number
  completed: number
}

export interface ViolationCategory {
  category: string
  count: number
}

export interface RiskDistribution {
  SAFE: number
  LOW: number
  MEDIUM: number
  HIGH: number
  CRITICAL: number
}

export interface AgentPerformance {
  agent_id: string
  total_calls: number
  avg_risk_score: number
  critical_violations: number
  flagged_calls: number
  violation_rate: number
}

export interface PaginatedResponse<T> {
  total: number
  page: number
  page_size: number
  items: T[]
}
