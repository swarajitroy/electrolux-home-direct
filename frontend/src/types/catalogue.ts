export type OfferFilter = 'all' | 'fits_space' | 'compact';

export interface Dimensions {
  width?: number;
  height?: number;
  depth?: number;
}

export interface EligibilityRequest {
  postcode: string;
  market: string;
  dimensions?: Dimensions;
  filter: OfferFilter;
}

export interface EarliestWindow {
  id: string;
  starts_at: string;
  ends_at: string;
}

/** Mirrors backend `OfferOut`. Price is in minor units and is displayed, never calculated. */
export interface Offer {
  sku: string;
  name: string;
  model_reference: string;
  category: string;
  size_class: string;
  attributes: Record<string, unknown>;
  price_minor: number;
  currency: string;
  fits_space: boolean;
  earliest_window: EarliestWindow | null;
}

export interface FilterCounts {
  all: number;
  fits_space: number;
  compact: number;
}

export interface EligibilityResponse {
  offers: Offer[];
  guardrail_version: string;
  filter_counts: FilterCounts;
  hidden_count: number;
}
