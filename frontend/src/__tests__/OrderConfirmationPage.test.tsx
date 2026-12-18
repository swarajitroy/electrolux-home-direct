import { screen } from '@testing-library/react';
import { Route, Routes } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import OrderConfirmationPage from '../pages/OrderConfirmationPage';
import { setToken } from '../lib/api-client';
import { jsonResponse, renderApp } from './render';
import { mockApi } from './shared-fixtures';

const tree = (
  <Routes>
    <Route path="/orders/:orderId" element={<OrderConfirmationPage />} />
  </Routes>
);

function order(over: Record<string, unknown> = {}, bookingStatus = 'committed') {
  return {
    id: 'o1', reference: 'HD-SAMPLE-0001', status: 'job_sheet_issued', payment_status: 'authorized', total_minor: 100, currency: 'EUR', created_at: '2030-03-13T09:47:00Z',
    booking: { id: 'b1', status: bookingStatus, window_id: 'w1', starts_at: '2030-03-14T10:00:00Z', ends_at: '2030-03-14T12:00:00Z', partner_reference: null, installation_requested: true, haul_away_requested: true },
    services: { installation: true, haul_away: true }, fit_result: null,
    timeline: [{ kind: 'event', name: 'order.created', occurred_at: '2030-03-13T09:47:00Z' }], damage_cases: [], ...over,
  };
}

function status(over: Record<string, unknown> = {}) {
  return {
    order_id: 'o1', order_reference: 'HD-SAMPLE-0001', order_status: 'job_sheet_issued', delivered_at: null, collection: null, asset: null,
    payment_status: 'authorized', payment_label: 'Payment due', needs_attention: false,
    messages: [{ kind: 'reminder', channel: 'sms', status: 'sent', body: 'Order HD-SAMPLE-0001. Your delivery is booked.', sent_at: null }], ...over,
  };
}

function setup(o: unknown, s: unknown) {
  setToken('t');
  mockApi((url) => {
    if (url.endsWith('/orders/o1/status')) return jsonResponse(s);
    if (url.endsWith('/orders/o1')) return jsonResponse(o);
    return undefined;
  });
}

describe('OrderConfirmationPage', () => {
  it('shows the reference, badges, payment text, timeline and server message', async () => {
    setup(order(), status());
    renderApp(tree, '/orders/o1');
    expect(await screen.findByRole('heading', { name: 'Your order is placed' })).toBeInTheDocument();
    expect(screen.getByText('HD-SAMPLE-0001', { selector: '.sh-ref' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Copy order reference' })).toBeInTheDocument();
    expect(screen.getAllByText('Booked').length).toBeGreaterThan(0);
    expect(screen.getAllByText('Payment approved').length).toBeGreaterThan(0);
    expect(screen.getByText('Your card was approved. The money has not been taken yet.')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'What happens next' })).toBeInTheDocument();
    expect(screen.getByText('Order HD-SAMPLE-0001. Your delivery is booked.')).toBeInTheDocument();
    expect(screen.getAllByText('Waiting').length).toBe(2);
    expect(screen.queryByRole('heading', { name: 'After delivery' })).not.toBeInTheDocument();
  });

  it('shows the confirming state when the window is held', async () => {
    setup(order({ status: 'created' }, 'held'), status({ order_status: 'created' }));
    renderApp(tree, '/orders/o1');
    expect(await screen.findByText(/We are confirming your delivery window/)).toBeInTheDocument();
    expect(screen.getByText('Window held')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Check again' })).toBeInTheDocument();
  });

  it('shows Not booked when the booking failed', async () => {
    setup(order({ status: 'created' }, 'failed'), status({ order_status: 'created' }));
    renderApp(tree, '/orders/o1');
    expect(await screen.findByText('Not booked')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Choose another window' })).toBeInTheDocument();
  });

  it('shows the payment problem and needs-attention notice from the server', async () => {
    setup(order(), status({ payment_label: 'Payment problem', needs_attention: true }));
    renderApp(tree, '/orders/o1');
    expect(await screen.findByText('Needs attention')).toBeInTheDocument();
    expect(screen.getAllByText('Payment problem').length).toBeGreaterThan(0);
  });

  it('shows the after delivery section once delivered', async () => {
    setup(
      order({ status: 'delivered' }),
      status({ order_status: 'delivered', delivered_at: '2030-03-14T10:42:00Z', payment_label: 'Paid', collection: { status: 'collected', label: 'Collected' }, asset: { asset_id: 'a1', serial_number: 'SAMPLE-SN-4402', registration_status: 'registered' } }),
    );
    renderApp(tree, '/orders/o1');
    expect(await screen.findByRole('heading', { name: 'After delivery' })).toBeInTheDocument();
    expect(screen.getByText('Old unit collected')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Report damage' })).toHaveAttribute('href', '/orders/o1/report-damage');
  });

  it('shows a denied notice for another customer order', async () => {
    setToken('t');
    mockApi(() => jsonResponse({ detail: 'FORBIDDEN' }, 403));
    renderApp(tree, '/orders/o1');
    expect(await screen.findByRole('heading', { name: 'You cannot view this order' })).toBeInTheDocument();
  });
});
