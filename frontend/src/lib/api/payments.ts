import { api } from '../api-client';
import type { PaymentAuthorizationRequest, PaymentResponse } from '../../types';

/** POST /payments/authorizations with the token from the provider-hosted fields. Never card data. */
export function authorizePayment(body: PaymentAuthorizationRequest, key: string): Promise<PaymentResponse> {
  return api.post<PaymentResponse>('/payments/authorizations', body, { idempotencyKey: key });
}
