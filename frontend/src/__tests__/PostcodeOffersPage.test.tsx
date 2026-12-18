import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import PostcodeOffersPage from '../pages/PostcodeOffersPage';
import { resetShopping } from '../lib/shopping-state';
import type { EligibilityResponse } from '../types';
import { jsonResponse, renderApp } from './render';

const CONFIG = {
  market: 'SAMPLE',
  currency: 'EUR',
  locale: 'en-GB',
  statutory_period_days: 14,
  support: { hours: '', phone: '', email: '', channels: [] },
  capture_event: { event: 'x', wording: 'y' },
};

const WINDOW = { id: 'w1', starts_at: '2030-03-14T10:00:00Z', ends_at: '2030-03-14T12:00:00Z' };

function response(over: Partial<EligibilityResponse> = {}): EligibilityResponse {
  return {
    offers: [
      { sku: 'A', name: 'Fridge A', model_reference: 'EHD-A', category: 'fridge', size_class: 'large', attributes: { compact: false, capacity_litres: 360, is_new: true }, price_minor: 129900, currency: 'EUR', fits_space: true, earliest_window: WINDOW },
      { sku: 'B', name: 'Dishwasher B', model_reference: 'EHD-B', category: 'dishwasher', size_class: 'built_under', attributes: {}, price_minor: 59900, currency: 'EUR', fits_space: false, earliest_window: null },
    ],
    guardrail_version: 'g1',
    filter_counts: { all: 5, fits_space: 3, compact: 1 },
    hidden_count: 1,
    ...over,
  };
}

type Handler = (body: Record<string, unknown>) => Response | Promise<Response>;

function mockApi(handler: Handler) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, init) => {
    if (String(url).endsWith('/config/public')) return jsonResponse(CONFIG);
    return handler(JSON.parse(String(init?.body ?? '{}')) as Record<string, unknown>);
  });
}

beforeEach(() => resetShopping());
afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
});

async function submit(postcode = 'HD1 1AA') {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText('Delivery postcode'), postcode);
  await waitFor(() => expect(screen.getByRole('button', { name: 'Check delivery' })).toBeEnabled());
  await user.click(screen.getByRole('button', { name: 'Check delivery' }));
  return user;
}

describe('PostcodeOffersPage', () => {
  it('shows the initial form with labelled fields and no results', () => {
    mockApi(() => jsonResponse(response()));
    renderApp(<PostcodeOffersPage />);
    const input = screen.getByLabelText('Delivery postcode');
    expect(input).toHaveAttribute('autocomplete', 'postal-code');
    expect(screen.getByLabelText('Width of the space, in millimetres')).toBeInTheDocument();
    expect(screen.getByText('Step 1 of 5: Postcode and products')).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Appliances you can have delivered' })).not.toBeInTheDocument();
  });

  it('shows server counts, prices and windows exactly as returned', async () => {
    mockApi(() => jsonResponse(response()));
    renderApp(<PostcodeOffersPage />);
    await submit();
    expect(await screen.findByRole('heading', { name: 'Fridge A' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'All (5)' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Fits my space (3)' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Compact (1)' })).toBeInTheDocument();
    expect(screen.getByText(/Some appliances are not shown/, { selector: 'p.notice-title' })).toBeInTheDocument();
    expect(screen.getByText('Delivery confirmed')).toBeInTheDocument();
    expect(screen.getByText(/No delivery window is available for this product right now. We make no estimate./)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'See delivery options for Dishwasher B' })).toBeInTheDocument();
    expect(screen.getByText('New')).toBeInTheDocument();
  });

  it('re-calls the endpoint with the filter instead of filtering locally', async () => {
    const spy = mockApi(() => jsonResponse(response()));
    renderApp(<PostcodeOffersPage />);
    const user = await submit();
    await screen.findByRole('heading', { name: 'Fridge A' });
    await user.click(screen.getByRole('button', { name: 'Compact (1)' }));
    await waitFor(() => {
      const bodies = spy.mock.calls.filter(([u]) => String(u).includes('eligibility')).map(([, i]) => JSON.parse(String(i?.body)) as { filter: string });
      expect(bodies.map((b) => b.filter)).toEqual(['all', 'compact']);
    });
    expect(screen.getByRole('heading', { name: 'Fridge A' })).toBeInTheDocument();
  });

  it('sends the measurements the shopper entered', async () => {
    const spy = mockApi(() => jsonResponse(response()));
    renderApp(<PostcodeOffersPage />);
    const user = userEvent.setup();
    await user.type(screen.getByLabelText('Delivery postcode'), 'HD1 1AA');
    await user.type(screen.getByLabelText('Width of the space, in millimetres'), '600');
    await waitFor(() => expect(screen.getByRole('button', { name: 'Check delivery' })).toBeEnabled());
    await user.click(screen.getByRole('button', { name: 'Check delivery' }));
    await screen.findByRole('heading', { name: 'Fridge A' });
    const call = spy.mock.calls.find(([u]) => String(u).includes('eligibility'));
    expect(JSON.parse(String(call?.[1]?.body))).toMatchObject({ postcode: 'HD1 1AA', market: 'SAMPLE', dimensions: { width: 600 } });
    expect(screen.getByText(/3 appliances match your space/)).toBeInTheDocument();
  });

  it('shows the not covered state with the field error when nothing is returned', async () => {
    mockApi(() => jsonResponse(response({ offers: [], filter_counts: { all: 0, fits_space: 0, compact: 0 }, hidden_count: 0 })));
    renderApp(<PostcodeOffersPage />);
    await submit('ZZ9 9ZZ');
    expect(await screen.findByText('We could not confirm delivery to this postcode')).toBeInTheDocument();
    expect(screen.getByText('Error: Postcode: enter the postcode where the appliance will be delivered.')).toBeInTheDocument();
    expect(screen.getByLabelText('Delivery postcode')).toHaveAttribute('aria-invalid', 'true');
    expect(screen.getByRole('button', { name: 'Change postcode' })).toBeInTheDocument();
  });

  it('shows the lookup failed alert and retries', async () => {
    let calls = 0;
    mockApi(() => {
      calls += 1;
      return calls === 1 ? jsonResponse({ detail: 'PARTNER_TIMEOUT' }, 503) : jsonResponse(response());
    });
    renderApp(<PostcodeOffersPage />);
    const user = await submit();
    const alert = await screen.findByRole('alert');
    expect(within(alert).getByText('We are still checking')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Talk to a person' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Check again' }));
    expect(await screen.findByRole('heading', { name: 'Fridge A' })).toBeInTheDocument();
  });

  it('shows the loading text and, after 5 seconds, the slow message with Try again', async () => {
    mockApi(() => new Promise<Response>(() => undefined));
    renderApp(<PostcodeOffersPage />);
    await waitFor(() => expect(screen.getByLabelText('Delivery postcode')).toBeInTheDocument());
    const user = userEvent.setup();
    await user.type(screen.getByLabelText('Delivery postcode'), 'HD1 1AA');
    await waitFor(() => expect(screen.getByRole('button', { name: 'Check delivery' })).toBeEnabled());
    vi.useFakeTimers({ shouldAdvanceTime: true });
    await user.click(screen.getByRole('button', { name: 'Check delivery' }));
    expect(await screen.findByText('Checking delivery for the postcode you entered.')).toBeInTheDocument();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(5100);
    });
    expect(screen.getByText('This is taking longer than usual.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument();
  });
});
