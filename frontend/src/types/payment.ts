export interface PaymentAuthorizationRequest {
  checkout_quote_id: string;
  payment_token: string;
  amount_minor: number;
  currency: string;
}

export interface PaymentResponse {
  id: string;
  status: 'authorized' | 'captured' | 'capture_pending' | 'capture_failed' | 'authorization_failed';
  provider_reference: string;
  amount_minor: number | null;
  currency: string | null;
  capture_event: string | null;
}
