import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import CheckoutPage from '../pages/CheckoutPage';
import { setToken } from '../lib/api-client';
import { resetShopping, updateShopping } from '../lib/shopping-state';
import { jsonResponse, renderApp } from './render';
import { mockApi, PRODUCT, QUOTE, WINDOW } from './shared-fixtures';

const tree = (
  <Routes>
    <Route path="/checkout" element={<CheckoutPage />} />
    <Route path="/orders/:orderId" element={<p>order page</p>} />
  </Routes>
);

const PAYMENT = { id: 'p1', status: 'authorized', provider_reference: 'PSP-1', amount_minor: 137700, currency: 'EUR', capture_event: 'delivery' };
const ORDER = { id: 'o1', reference: 'HD-1' };

function sendToken(token = 'tok_test_approve') {
  act(() => {
    window.dispatchEvent(new MessageEvent('message', { origin: window.location.origin, data: { type: 'psp.token', token } }));
  });
}

function calls(spy: ReturnType<typeof mockApi>, suffix: string) {
  return spy.mock.calls.filter(([u]) => String(u).endsWith(suffix));
}

describe('CheckoutPage', () => {
  beforeEach(() => {
    setToken('t');
    updateShopping({ postcode: 'HD1 1AA', product: PRODUCT, window: WINDOW, quote: QUOTE, quotedAt: '2030-03-14T09:00:00Z', services: ['installation'] });
  });
  afterEach(() => resetShopping());

  it('renders the delivery summary, hold notice, payment frame and order summary', async () => {
    mockApi(() => undefined);
    renderApp(tree, '/checkout');
    expect(await screen.findByRole('heading', { name: 'Review and pay' })).toBeInTheDocument();
    expect(screen.getByText('Your window is held for you')).toBeInTheDocument();
    expect(screen.getByTitle('Payment provider card fields')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Read the payment terms' })).toHaveAttribute('href', expect.stringContaining('/sandbox/psp/terms'));
    expect(within(screen.getByRole('complementary', { name: 'Your order' })).getByText('€1,377.00')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Back to add-ons' })).toBeInTheDocument();
  });

  it('asks for card details before submitting anything', async () => {
    const spy = mockApi(() => undefined);
    renderApp(tree, '/checkout');
    const user = userEvent.setup();
    await user.click(await screen.findByRole('button', { name: 'Pay and place order' }));
    expect(await screen.findByText('Enter your card details first')).toBeInTheDocument();
    expect(calls(spy, '/payments/authorizations')).toHaveLength(0);
  });

  it('authorises, creates the order, reserves capacity and opens the order', async () => {
    const spy = mockApi((u) => {
      if (u.endsWith('/payments/authorizations')) return jsonResponse(PAYMENT, 201);
      if (u.endsWith('/orders')) return jsonResponse(ORDER, 201);
      if (u.endsWith('/orders/o1/capacity-reservations')) return jsonResponse({ order_id: 'o1' }, 201);
      return undefined;
    });
    renderApp(tree, '/checkout');
    const user = userEvent.setup();
    await screen.findByRole('button', { name: 'Pay and place order' });
    sendToken();
    await user.click(screen.getByRole('button', { name: 'Pay and place order' }));
    expect(await screen.findByText('order page')).toBeInTheDocument();
    const auth = calls(spy, '/payments/authorizations')[0];
    expect(JSON.parse(String(auth[1]?.body))).toEqual({ checkout_quote_id: 'q1', payment_token: 'tok_test_approve', amount_minor: 137700, currency: 'EUR' });
    expect((auth[1]?.headers as Record<string, string>)['Idempotency-Key']).toBeTruthy();
    expect(JSON.parse(String(calls(spy, '/orders')[0][1]?.body))).toEqual({ checkout_quote_id: 'q1', payment_id: 'p1' });
  });

  it('shows a declined card, keeps the window held and clears the token', async () => {
    mockApi((u) => (u.endsWith('/payments/authorizations') ? jsonResponse({ detail: 'PAYMENT_AUTHORIZATION_FAILED' }, 409) : undefined));
    renderApp(tree, '/checkout');
    const user = userEvent.setup();
    await screen.findByRole('button', { name: 'Pay and place order' });
    sendToken('tok_test_decline');
    await user.click(screen.getByRole('button', { name: 'Pay and place order' }));
    expect(await screen.findByText('Your card was not approved')).toBeInTheDocument();
    expect(screen.getByText(/Your window is still held until/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Try another card' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Try another card' }));
    expect(screen.queryByText('Your card was not approved')).not.toBeInTheDocument();
  });

  it('reuses the same Idempotency-Key when checking again after a partner timeout', async () => {
    let n = 0;
    const spy = mockApi((u) => {
      if (u.endsWith('/payments/authorizations')) {
        n += 1;
        return n === 1 ? jsonResponse({ detail: 'PARTNER_TIMEOUT' }, 503) : jsonResponse(PAYMENT, 201);
      }
      if (u.endsWith('/orders')) return jsonResponse(ORDER, 201);
      if (u.endsWith('/capacity-reservations')) return jsonResponse({ order_id: 'o1' }, 201);
      return undefined;
    });
    renderApp(tree, '/checkout');
    const user = userEvent.setup();
    await screen.findByRole('button', { name: 'Pay and place order' });
    sendToken();
    await user.click(screen.getByRole('button', { name: 'Pay and place order' }));
    expect(await screen.findByText('We are still checking')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Check again' }));
    expect(await screen.findByText('order page')).toBeInTheDocument();
    const keys = calls(spy, '/payments/authorizations').map(([, i]) => (i?.headers as Record<string, string>)['Idempotency-Key']);
    expect(keys).toHaveLength(2);
    expect(keys[0]).toBe(keys[1]);
  });

  it('shows window no longer held when capacity is gone', async () => {
    mockApi((u) => {
      if (u.endsWith('/payments/authorizations')) return jsonResponse(PAYMENT, 201);
      if (u.endsWith('/orders')) return jsonResponse({ detail: 'CAPACITY_UNAVAILABLE' }, 409);
      return undefined;
    });
    renderApp(tree, '/checkout');
    const user = userEvent.setup();
    await screen.findByRole('button', { name: 'Pay and place order' });
    sendToken();
    await user.click(screen.getByRole('button', { name: 'Pay and place order' }));
    expect(await screen.findByText('That window is no longer available')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Choose another window' })).toBeInTheDocument();
  });

  it('re-quotes when the price has expired', async () => {
    const spy = mockApi((u) => {
      if (u.endsWith('/payments/authorizations')) return jsonResponse({ detail: 'CONFLICT' }, 409);
      if (u.endsWith('/checkout/quotes')) return jsonResponse({ ...QUOTE, id: 'q2' }, 201);
      return undefined;
    });
    renderApp(tree, '/checkout');
    const user = userEvent.setup();
    await screen.findByRole('button', { name: 'Pay and place order' });
    sendToken();
    await user.click(screen.getByRole('button', { name: 'Pay and place order' }));
    await user.click(await screen.findByRole('button', { name: 'Update price' }));
    await waitFor(() => expect(calls(spy, '/checkout/quotes')).toHaveLength(1));
    await waitFor(() => expect(screen.queryByText('This price has expired')).not.toBeInTheDocument());
  });

  it('shows the earlier-request state on a replay conflict', async () => {
    mockApi((u) => (u.endsWith('/payments/authorizations') ? jsonResponse({ detail: 'IDEMPOTENCY_KEY_REUSED' }, 409) : undefined));
    renderApp(tree, '/checkout');
    const user = userEvent.setup();
    await screen.findByRole('button', { name: 'Pay and place order' });
    sendToken();
    await user.click(screen.getByRole('button', { name: 'Pay and place order' }));
    expect(await screen.findByText('We found your earlier request')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Show my earlier result' })).toBeInTheDocument();
  });

  it('shows the offline state when the network fails', async () => {
    mockApi((u) => {
      if (u.endsWith('/payments/authorizations')) throw new TypeError('Failed to fetch');
      return undefined;
    });
    renderApp(tree, '/checkout');
    const user = userEvent.setup();
    await screen.findByRole('button', { name: 'Pay and place order' });
    sendToken();
    await user.click(screen.getByRole('button', { name: 'Pay and place order' }));
    expect(await screen.findByText('You appear to be offline')).toBeInTheDocument();
  });

  it('disables the button and ignores further presses while working', async () => {
    let release: (r: Response) => void = () => undefined;
    const spy = mockApi((u) => (u.endsWith('/payments/authorizations') ? new Promise<Response>((res) => { release = res; }) : undefined));
    renderApp(tree, '/checkout');
    const user = userEvent.setup();
    await screen.findByRole('button', { name: 'Pay and place order' });
    sendToken();
    await user.click(screen.getByRole('button', { name: 'Pay and place order' }));
    const working = await screen.findByRole('button', { name: 'Working' });
    expect(working).toBeDisabled();
    expect(screen.getByText(/Placing your order\. Further presses are ignored/)).toBeInTheDocument();
    await user.click(working);
    expect(calls(spy, '/payments/authorizations')).toHaveLength(1);
    release(jsonResponse({ detail: 'PAYMENT_AUTHORIZATION_FAILED' }, 409));
    await screen.findByText('Your card was not approved');
  });

  it('asks the shopper to review the order when there is no quote', async () => {
    resetShopping();
    mockApi(() => undefined);
    renderApp(tree, '/checkout');
    expect(await screen.findByText('Review your order first')).toBeInTheDocument();
  });
});
