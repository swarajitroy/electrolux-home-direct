/** FR-015 damage report and FR-016 policy decision. The decision is informational: execution_available is always false. */

export interface DamageCaseRequest {
  order_line_id: string;
  reason: 'damaged';
  description?: string;
  photo_references: string[];
  customer_id?: number;
}

export interface DamageCase {
  id: string;
  reference: string;
  order_line_id: string;
  order_reference: string;
  item_name: string;
  case_type: string;
  reason: string;
  status: string;
  channel: string;
  photo_count: number;
  created_at: string;
}

export type DecisionChannel = 'web' | 'care';

export interface PolicyDecision {
  decision_id: string;
  case_id: string;
  case_reference: string;
  case_status: string;
  rule_id: string;
  rule_version: string;
  rule_version_id: string;
  input_hash: string;
  outcome: 'remedy_eligible' | 'ineligible';
  fee_minor: number;
  currency: string;
  explanation: string;
  channel: DecisionChannel;
  decided_at: string;
  execution_available: false;
}
