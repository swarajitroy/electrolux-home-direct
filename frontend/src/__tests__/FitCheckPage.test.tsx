import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';
import FitCheckPage from '../pages/FitCheckPage';
import { setToken } from '../lib/api-client';
import { resetShopping, updateShopping } from '../lib/shopping-state';
import { jsonResponse, renderApp } from './render';
import { mockApi, PRODUCT, QUOTE, WINDOW } from './shared-fixtures';

const tree = (
  <Routes>
    <Route path="/fit-check" element={<FitCheckPage />} />
    <Route path="/checkout" element={<p>checkout page</p>} />
  </Routes>
);

function fit(result: string) {
  return { id: 'f1', sku: PRODUCT.sku, order_line_id: null, method: 'manual', result, reasons: [], measurements: {}, created_at: '2030-01-01T00:00:00Z' };
}

async function fill(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText('Narrowest doorway width, in millimetres'), '760');
  await user.type(screen.getByLabelText('Free space around the appliance for air, in millimetres'), '50');
  await user.click(screen.getByRole('radio', { name: /Hinges on the left/ }));
}

describe('FitCheckPage', () => {
  beforeEach(() => {
    setToken('t');
    updateShopping({ postcode: 'HD1 1AA', product: PRODUCT, window: WINDOW, width: '600', height: '850', depth: '600' });
  });
  afterEach(() => resetShopping());

  it('shows the step, kept window and prefilled cut-out', async () => {
    mockApi(() => undefined);
    renderApp(tree, '/fit-check');
    expect(await screen.findByRole('heading', { name: 'Check that it fits' })).toBeInTheDocument();
    expect(screen.getByText(/You are signed in\. Your postcode and chosen window are kept/)).toBeInTheDocument();
    expect(screen.getByLabelText('Width of the cut-out, in millimetres')).toHaveValue(600);
    expect(screen.getByText('Not checked yet')).toBeInTheDocument();
  });

  it('validates before calling the API', async () => {
    const spy = mockApi(() => undefined);
    renderApp(tree, '/fit-check');
    const user = userEvent.setup();
    await user.click(await screen.findByRole('button', { name: 'Check fit' }));
    expect(await screen.findByText('3 things need fixing.')).toBeInTheDocument();
    expect(spy.mock.calls.some(([u]) => String(u).includes('/fit-checks'))).toBe(false);
  });

  it.each([
    ['fits', 'It should fit'],
    ['fits_with_kit', 'It should fit with an install kit'],
    ['does_not_fit', 'It may not fit this space'],
  ])('shows the %s result returned by the system', async (result, title) => {
    mockApi((u) => (u.endsWith('/fit-checks') ? jsonResponse(fit(result), 201) : undefined));
    renderApp(tree, '/fit-check');
    const user = userEvent.setup();
    await screen.findByRole('button', { name: 'Check fit' });
    await fill(user);
    await user.click(screen.getByRole('button', { name: 'Check fit' }));
    const region = await screen.findByRole('region', { name: 'Fit result' });
    expect(region).toHaveTextContent(title);
    expect(screen.getByText(/Your fit result is saved with this order line/)).toBeInTheDocument();
    if (result === 'does_not_fit') {
      expect(screen.getByText('Narrowest doorway width: 760 mm')).toBeInTheDocument();
      expect(screen.getByRole('link', { name: 'Continue anyway' })).toBeInTheDocument();
      expect(screen.getByRole('link', { name: 'Change measurements' })).toBeInTheDocument();
    }
    expect(screen.getByRole('button', { name: 'Review your order' })).toBeEnabled();
  });

  it('requests a quote without prices and goes to checkout', async () => {
    const spy = mockApi((u) => (u.endsWith('/checkout/quotes') ? jsonResponse(QUOTE, 201) : undefined));
    renderApp(tree, '/fit-check');
    const user = userEvent.setup();
    await user.click(await screen.findByRole('checkbox', { name: /Installation/ }));
    await user.click(screen.getByRole('button', { name: 'Review your order' }));
    expect(await screen.findByText('checkout page')).toBeInTheDocument();
    const call = spy.mock.calls.find(([u]) => String(u).endsWith('/checkout/quotes'));
    const body = JSON.parse(String(call?.[1]?.body)) as Record<string, unknown>;
    expect(body).toEqual({ postcode: 'HD1 1AA', sku: PRODUCT.sku, window_id: 'w1', services: { installation: true, haul_away: false }, fit_check_id: null });
  });

  it('says so when the window is gone', async () => {
    mockApi((u) => (u.endsWith('/checkout/quotes') ? jsonResponse({ detail: 'CAPACITY_UNAVAILABLE' }, 409) : undefined));
    renderApp(tree, '/fit-check');
    const user = userEvent.setup();
    await user.click(await screen.findByRole('button', { name: 'Review your order' }));
    await waitFor(() => expect(screen.getByText('That window is no longer available')).toBeInTheDocument());
    expect(screen.getByRole('link', { name: 'Choose another window' })).toBeInTheDocument();
  });
});
