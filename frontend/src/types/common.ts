export interface SupportConfig {
  hours: string;
  phone: string;
  email: string;
  channels: string[];
}

export interface CaptureEventConfig {
  event: string;
  wording: string;
}

/** Mirrors backend `PublicConfig` (GET /config/public). `legal_text` is shown in the info bar when supplied. */
export interface PublicConfig {
  market: string;
  currency: string;
  locale: string;
  statutory_period_days: number;
  support: SupportConfig;
  capture_event: CaptureEventConfig;
  legal_text?: string;
}

export interface ListResponse<T> {
  items: T[];
  total: number;
}
