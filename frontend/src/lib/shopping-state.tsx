import { useSyncExternalStore } from 'react';
import type { CheckoutQuote, FitFormValues, FitResultCode, ServiceCode } from '../types';

export interface ChosenProduct {
  sku: string;
  name: string;
  model_reference: string;
  size_class: string;
}

export interface ChosenWindow {
  id: string;
  starts_at: string;
  ends_at: string;
}

export interface ShoppingState {
  postcode: string;
  width: string;
  height: string;
  depth: string;
  product: ChosenProduct | null;
  /** Optional services only; delivery is always included and is added when querying. */
  services: Exclude<ServiceCode, 'delivery'>[];
  window: ChosenWindow | null;
  /** Saved fit result (advisory) and the form values behind it. */
  fit: { id: string; result: FitResultCode; reasons: string[]; doorway: string } | null;
  fitForm: FitFormValues | null;
  /** The quote shown at checkout and when it was received. */
  quote: CheckoutQuote | null;
  quotedAt: string | null;
}

const KEY = 'hd.shopping';

const EMPTY: ShoppingState = { postcode: '', width: '', height: '', depth: '', product: null, services: [], window: null, fit: null, fitForm: null, quote: null, quotedAt: null };

function load(): ShoppingState {
  try {
    const raw = sessionStorage.getItem(KEY);
    if (raw) return { ...EMPTY, ...(JSON.parse(raw) as Partial<ShoppingState>) };
  } catch {
    // A corrupt entry is ignored; the session starts empty.
  }
  return EMPTY;
}

let state: ShoppingState = load();
const listeners = new Set<() => void>();

function emit(): void {
  try {
    sessionStorage.setItem(KEY, JSON.stringify(state));
  } catch {
    // Storage unavailable: state is still kept in memory for this page load.
  }
  listeners.forEach((l) => l());
}

/** Session-scoped shopping state (postcode, measurements, sku, services, window). */
export function getShopping(): ShoppingState {
  return state;
}

export function updateShopping(patch: Partial<ShoppingState>): void {
  state = { ...state, ...patch };
  emit();
}

export function resetShopping(): void {
  state = EMPTY;
  emit();
}

/** Re-reads the session store; used by tests after clearing sessionStorage. */
export function reloadShopping(): void {
  state = load();
  listeners.forEach((l) => l());
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useShopping(): ShoppingState {
  return useSyncExternalStore(subscribe, getShopping, getShopping);
}
