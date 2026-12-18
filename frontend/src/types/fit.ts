export type FitResultCode = 'fits' | 'fits_with_kit' | 'does_not_fit';

/** Mirrors backend `FitCheckRequest`. */
export interface FitCheckRequest {
  sku: string;
  method?: 'manual' | 'photo_assisted';
  cutout_width_mm: number;
  cutout_height_mm: number;
  cutout_depth_mm: number;
  door_swing_clear: boolean;
  ventilation_gap_mm?: number;
  doorway_width_mm?: number;
  has_stairs: boolean;
  has_lift: boolean;
}

/** Mirrors backend `FitCheckResponse`. */
export interface FitCheckResponse {
  id: string;
  sku: string;
  order_line_id: string | null;
  method: string;
  result: FitResultCode;
  reasons: string[];
  measurements: Record<string, unknown>;
  created_at: string;
}

export interface EvidenceUpload {
  reference: string;
  media_type: string;
  size_bytes: number;
  sha256: string;
}

/** The form's raw values; numbers stay strings until validated. */
export interface FitFormValues {
  width: string;
  height: string;
  depth: string;
  hinge: '' | 'left' | 'right';
  clearance: string;
  water: 'yes' | 'no';
  power: 'yes' | 'no';
  doorway: string;
  stairs: 'none' | 'stairs';
  lift: 'no' | 'yes';
}
