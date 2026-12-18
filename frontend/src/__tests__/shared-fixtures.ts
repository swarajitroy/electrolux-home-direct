import { vi } from 'vitest';
import { jsonResponse } from './render';
import type { CheckoutQuote } from '../types';

export const CONFIG = {
  market: 'SAMPLE', currency: 'EUR', locale: 'en-GB', statutory_period_days: 14,
  support: { hours: '', phone: '', email: '', channels: [] },
  capture_event: { event: 'delivery', wording: 'Payment is taken at delivery.' },
};
export const USER = { id: 1, email: 'd@x.test', display_name: 'D', role: 'customer' };
export const WINDOW = { id: 'w1', starts_at: '2030-03-14T10:00:00Z', ends_at: '2030-03-14T12:00:00Z' };
export const PRODUCT = { sku: 'FRIDGE-FF-600', name: 'Fridge freezer', model_reference: 'M-1', size_class: 'large' };
export const QUOTE: CheckoutQuote = {
  id: 'q1', sku: 'FRIDGE-FF-600', window_id: 'w1', services: { installation: true, haul_away: false }, fit_check_id: null,
  amounts: { appliance_minor: 129900, installation_minor: 4900, haul_away_minor: 0, delivery_fee_minor: 2900, total_minor: 137700, currency: 'EUR' },
  guardrail_version: 'g1', fee_explanation: { rule_name: 'Delivery fee rule', version: 'v3', text: 'Covers delivery to your postcode.' },
  status: 'quoted', expires_at: '2030-03-14T09:30:00Z', held_until: '2030-03-14T09:30:00Z', superseded_quote_ids: [],
};

export type Route = (url: string, init: RequestInit | undefined) => Response | Promise<Response> | undefined;

/** Mocks fetch: config and auth are answered; `route` handles the rest. */
export function mockApi(route: Route) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, init) => {
    const u = String(url);
    if (u.endsWith('/config/public')) return jsonResponse(CONFIG);
    if (u.endsWith('/auth/me')) return jsonResponse(USER);
    return (await route(u, init)) ?? jsonResponse({ detail: 'NOT_FOUND' }, 404);
  });
}
