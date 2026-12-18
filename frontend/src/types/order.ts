export interface CreateOrderRequest {
  checkout_quote_id: string;
  payment_id: string;
}

export interface Booking {
  id: string;
  status: string;
  window_id: string;
  starts_at: string;
  ends_at: string;
  partner_reference: string | null;
  installation_requested: boolean;
  haul_away_requested: boolean;
}

export interface OrderSummary {
  id: string;
  reference: string;
  status: string;
  payment_status: string;
  total_minor: number;
  currency: string;
  created_at: string;
}

export interface OrderDetail extends OrderSummary {
  booking: Booking | null;
  services: Record<string, boolean>;
  fit_result: { id: string; result: string } | null;
}

export interface ReservationResponse {
  order_id: string;
  order_status: string;
  booking: Booking;
}
