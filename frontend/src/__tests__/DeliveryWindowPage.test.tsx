import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import DeliveryWindowPage from '../pages/DeliveryWindowPage';
import { setToken } from '../lib/api-client';
import { resetShopping, updateShopping } from '../lib/shopping-state';
import { jsonResponse, renderApp } from './render';

const CONFIG = {
  market: 'SAMPLE',
  currency: 'EUR',
  locale: 'en-GB',
  statutory_period_days: 14,
  support: { hours: '', phone: '', email: '', channels: [] },
  capture_event: { event: 'x', wording: 'y' },
};
const USER = { id: 1, email: 'd@x.test', display_name: 'D', role: 'customer' };
const W1 = { id: 'w1', starts_at: '2030-03-14T10:00:00Z', ends_at: '2030-03-14T12:00:00Z' };
const W2 = { id: 'w2', starts_at: '2030-03-14T14:00:00Z', ends_at: '2030-03-14T16:00:00Z' };

type Handler = (body: { services: string[] }) => Response | Promise<Response>;

function mockApi(handler: Handler) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async (url, init) => {
    const u = String(url);
    if (u.endsWith('/config/public')) return jsonResponse(CONFIG);
    if (u.endsWith('/auth/me')) return jsonResponse(USER);
    return handler(JSON.parse(String(init?.body ?? '{}')) as { services: string[] });
  });
}

const tree = (
  <Routes>
    <Route path="/delivery-window" element={<DeliveryWindowPage />} />
    <Route path="/fit-check" element={<p>fit check page</p>} />
    <Route path="/" element={<p>offers page</p>} />
    <Route path="/login" element={<p>login page</p>} />
  </Routes>
);

beforeEach(() => {
  resetShopping();
  updateShopping({
    postcode: 'HD1 1AA',
    product: { sku: 'A', name: 'Fridge A', model_reference: 'EHD-A', size_class: 'large' },
  });
});
afterEach(() => vi.restoreAllMocks());

describe('DeliveryWindowPage', () => {
  it('redirects to the offers when no appliance was chosen', () => {
    resetShopping();
    mockApi(() => jsonResponse({ windows: [], message: null }));
    renderApp(tree, '/delivery-window');
    expect(screen.getByText('Choose an appliance first')).toBeInTheDocument();
  });

  it('lists server windows, shows the summary and the chosen state', async () => {
    mockApi(() => jsonResponse({ windows: [W1, W2], message: null }));
    renderApp(tree, '/delivery-window');
    const radios = await screen.findAllByRole('radio');
    expect(radios).toHaveLength(2);
    expect(screen.getByText(/2 delivery windows found for delivery/)).toBeInTheDocument();
    expect(screen.getByText(/Last confirmed/)).toBeInTheDocument();
    expect(screen.getByText('Not chosen yet')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Continue to fit and add-ons' })).toBeDisabled();
    await userEvent.setup().click(radios[0]);
    expect(screen.getByText(/held for you only when you review your order/)).toBeInTheDocument();
    expect(screen.queryByText('Not chosen yet')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Continue to fit and add-ons' })).toBeEnabled();
  });

  it('re-queries with the services toggled when Update windows is pressed', async () => {
    const spy = mockApi(() => jsonResponse({ windows: [W1], message: null }));
    renderApp(tree, '/delivery-window');
    await screen.findAllByRole('radio');
    const user = userEvent.setup();
    expect(screen.getByRole('checkbox', { name: /Delivery/ })).toBeDisabled();
    await user.click(screen.getByRole('checkbox', { name: /Installation/ }));
    await user.click(screen.getByRole('button', { name: 'Update windows' }));
    await waitFor(() => {
      const bodies = spy.mock.calls.filter(([u]) => String(u).includes('windows/query')).map(([, i]) => JSON.parse(String(i?.body)) as { services: string[] });
      expect(bodies[bodies.length - 1].services).toEqual(['delivery', 'installation']);
    });
  });

  it('shows the no windows state with the server message', async () => {
    mockApi(() => jsonResponse({ windows: [], message: 'No delivery window is available' }));
    renderApp(tree, '/delivery-window');
    expect(await screen.findByText('No delivery windows are available')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Contact support' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Change services' })).toBeInTheDocument();
  });

  it('shows the pending state and no windows on partner timeout', async () => {
    mockApi(() => jsonResponse({ detail: 'PARTNER_TIMEOUT' }, 503));
    renderApp(tree, '/delivery-window');
    expect(await screen.findByText('We are still checking')).toBeInTheDocument();
    expect(screen.queryByRole('radio')).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Check again' })).toBeInTheDocument();
  });

  it('opens the sign-in dialog with focus on its heading and returns focus on close', async () => {
    mockApi(() => jsonResponse({ windows: [W1], message: null }));
    renderApp(tree, '/delivery-window');
    const user = userEvent.setup();
    await user.click((await screen.findAllByRole('radio'))[0]);
    const cont = screen.getByRole('button', { name: 'Continue to fit and add-ons' });
    await user.click(cont);
    const heading = await screen.findByRole('heading', { name: 'Sign in to continue' });
    expect(heading).toHaveFocus();
    expect(screen.getByRole('dialog')).toHaveAttribute('aria-modal', 'true');
    await user.click(screen.getByRole('button', { name: 'Close sign-in dialog' }));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(cont).toHaveFocus();
  });

  it('continues to fit check when signed in and the window is still offered', async () => {
    setToken('t');
    mockApi(() => jsonResponse({ windows: [W1], message: null }));
    renderApp(tree, '/delivery-window');
    const user = userEvent.setup();
    await user.click((await screen.findAllByRole('radio'))[0]);
    await waitFor(() => expect(screen.getByRole('button', { name: 'Continue to fit and add-ons' })).toBeEnabled());
    await user.click(screen.getByRole('button', { name: 'Continue to fit and add-ons' }));
    expect(await screen.findByText('fit check page')).toBeInTheDocument();
  });

  it('tells the shopper when the chosen window is gone', async () => {
    setToken('t');
    let calls = 0;
    mockApi(() => {
      calls += 1;
      return jsonResponse({ windows: calls === 1 ? [W1, W2] : [W2], message: null });
    });
    renderApp(tree, '/delivery-window');
    const user = userEvent.setup();
    await user.click((await screen.findAllByRole('radio'))[0]);
    await user.click(screen.getByRole('button', { name: 'Continue to fit and add-ons' }));
    expect(await screen.findByText('That window is no longer available')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Choose another window' })).toBeInTheDocument();
    expect(screen.getByText('Not chosen yet')).toBeInTheDocument();
  });
});
