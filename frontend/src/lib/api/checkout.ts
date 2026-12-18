import { api } from '../api-client';
import type { CheckoutQuote, QuoteRequest } from '../../types';

/** POST /checkout/quotes. The client sends no prices; amounts come back from the server. */
export function createQuote(body: QuoteRequest): Promise<CheckoutQuote> {
  return api.post<CheckoutQuote>('/checkout/quotes', body);
}
