export interface QuoteServices {
  installation: boolean;
  haul_away: boolean;
}

export interface QuoteRequest {
  postcode: string;
  sku: string;
  window_id: string;
  services: QuoteServices;
  fit_check_id: string | null;
}

export interface QuoteAmounts {
  appliance_minor: number;
  installation_minor: number;
  haul_away_minor: number;
  delivery_fee_minor: number;
  total_minor: number;
  currency: string;
}

export interface FeeExplanation {
  rule_name: string;
  version: string;
  text: string;
}

/** Mirrors backend checkout quote response. Amounts are displayed exactly as returned. */
export interface CheckoutQuote {
  id: string;
  sku: string;
  window_id: string;
  services: QuoteServices;
  fit_check_id: string | null;
  amounts: QuoteAmounts;
  guardrail_version: string;
  fee_explanation: FeeExplanation;
  status: string;
  expires_at: string;
  held_until: string;
  superseded_quote_ids: string[];
}
