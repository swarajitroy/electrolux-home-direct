import type { OrderDetail } from './order';

export interface TimelineEntry {
  kind: 'audit' | 'event';
  name: string;
  occurred_at: string;
}

export interface DamageCaseRef {
  id: string;
  reference: string;
  status: string;
}

export interface OrderItem {
  order_line_id: string;
  sku: string;
  category: string;
  price_minor: number;
  serial_number: string | null;
}

/** GET /orders/{id} as the crew and care screens read it. */
export interface FulfilmentOrder extends OrderDetail {
  item?: OrderItem | null;
  items?: OrderItem[];
  timeline?: TimelineEntry[];
  damage_cases?: DamageCaseRef[];
}

export interface JobSheetPayload {
  order_reference: string;
  job_type: string;
  appliance: { order_line_id: string; sku: string; category: string };
  order_line_ids?: string[];
  window: { starts_at: string; ends_at: string };
  services: { installation: boolean; haul_away: boolean };
  fit: { result: string; cutout_mm?: { width: number; height: number; depth: number } | null } | null;
  access: { doorway_width_mm: number | null; has_stairs: boolean | null; has_lift: boolean | null } | null;
}

export interface JobSheetVersion {
  id: string;
  version: number;
  status: string;
  created_at: string;
  payload: JobSheetPayload | null;
}

export interface JobSheetHistoryEntry {
  version: number;
  status: string;
  created_at: string;
  changed_fields: string[];
}

export interface JobSheet {
  order_id: string;
  order_reference: string;
  order_line_ids: string[];
  order_status: string;
  current_version: number | null;
  current_status: string | null;
  versions: JobSheetVersion[];
  history: JobSheetHistoryEntry[];
}

export interface DispatchResponse {
  order_id: string;
  order_reference: string;
  order_status: string;
  order_line_id: string;
  serial_number: string;
  asset_id: string;
  asset_registration_status: string;
  capture_requested: boolean;
  idempotent_replay: boolean;
}

export type HaulAwayStatus = 'collected' | 'declined' | 'exceptioned' | 'not_requested';

export interface DeliveryEvidenceRequest {
  photo_references: string[];
  signature_reference: string;
  haul_away_status: HaulAwayStatus;
  haul_away_reason?: string;
}

export interface DeliveryEvidenceResponse {
  order_id: string;
  order_reference: string;
  order_status: string;
  evidence_id: string;
  photo_count: number;
  signature_captured: boolean;
  haul_away_status: HaulAwayStatus;
  capture_requested: boolean;
  delivery_exception: boolean;
  idempotent_replay: boolean;
}

export type MissingEvidence = 'photos' | 'signature' | 'haul_away_status' | 'haul_away_reason';

export interface EvidenceStatus {
  order_id: string;
  order_reference: string;
  order_status: string;
  dispatch_serial_status: string;
  serial_number: string | null;
  photo_count: number;
  signature_captured: boolean;
  haul_away_status: HaulAwayStatus | null;
  evidence_complete: boolean;
  occurred_at: string | null;
}
