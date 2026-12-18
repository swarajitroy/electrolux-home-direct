import { screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { Route, Routes } from 'react-router-dom';
import CareOrderPage from '../pages/CareOrderPage';
import { jsonResponse, renderApp } from './render';
import { mockApi } from './shared-fixtures';

const CARE = { id: 3, email: 's@x.test', display_name: 'Sara', role: 'care' };

const ORDER = {
  id: 'o2', reference: 'HD-SAMPLE-0002', status: 'capacity_reserved', payment_status: 'captured', total_minor: 137700, currency: 'EUR', created_at: '2030-03-13T09:00:00Z',
  booking: { id: 'b', status: 'committed', window_id: 'w', starts_at: '2030-03-14T10:00:00Z', ends_at: '2030-03-14T12:00:00Z', partner_reference: null, installation_requested: true, haul_away_requested: true },
  services: { installation: true, haul_away: true }, fit_result: null, timeline: [{ kind: 'event', name: 'order.created', occurred_at: '2030-03-13T09:47:00Z' }], damage_cases: [],
};
const EVIDENCE = { order_id: 'o2', order_reference: 'HD-SAMPLE-0002', order_status: 'delivered', dispatch_serial_status: 'scanned:registered', serial_number: 'SAMPLE-SN-4402', photo_count: 2, signature_captured: true, haul_away_status: 'collected', evidence_complete: true, occurred_at: null };
const ASSET = { asset: { id: 'a', serial_number: 'SAMPLE-SN-4402', product_sku: 'FRIDGE-FF-600', registration_source: 'Home Direct order', registration_status: 'registered', customer_reference: 'CUST-1', order_reference: 'HD-SAMPLE-0002' }, service_reference: { status: 'found', code: 'SERVICE_REFERENCE_FOUND' } };

function setup(overrides: Record<string, Response> = {}) {
  sessionStorage.setItem('hd.token', 't');
  mockApi((url) => {
    if (url.endsWith('/auth/me')) return jsonResponse(CARE);
    for (const [suffix, res] of Object.entries(overrides)) if (url.endsWith(suffix)) return res.clone();
    if (url.endsWith('/orders/o2')) return jsonResponse(ORDER);
    if (url.endsWith('/orders/o2/job-sheet')) return jsonResponse({ order_id: 'o2', order_reference: 'HD-SAMPLE-0002', order_line_ids: [], order_status: 'x', current_version: null, current_status: null, versions: [], history: [] });
    if (url.endsWith('/orders/o2/evidence')) return jsonResponse(EVIDENCE);
    if (url.endsWith('/orders/o2/asset')) return jsonResponse(ASSET);
    return undefined;
  });
  renderApp(<Routes><Route path="/care/orders/:orderId" element={<CareOrderPage />} /></Routes>, '/care/orders/o2');
}

describe('CareOrderPage', () => {
  afterEach(() => vi.restoreAllMocks());

  it('shows the read-only record exactly as the backend returned it', async () => {
    setup();
    expect(await screen.findByRole('heading', { name: 'Order HD-SAMPLE-0002' })).toBeInTheDocument();
    expect(screen.getByText('Delivery booked (capacity reserved)')).toBeInTheDocument();
    expect(screen.getByText('Total paid and due')).toBeInTheDocument();
    expect(screen.getAllByText('SAMPLE-SN-4402').length).toBeGreaterThan(0);
    expect(screen.getByText('Home Direct order')).toBeInTheDocument();
    expect(screen.getByText('Context from the customer')).toBeInTheDocument();
  });

  it('has no capture, edit or remedy control', async () => {
    setup();
    await screen.findByRole('heading', { name: 'Order HD-SAMPLE-0002' });
    expect(screen.queryByRole('button', { name: /capture|refund|edit|override|remedy/i })).toBeNull();
  });

  it('disables the Damage case link when the order has no case', async () => {
    setup();
    await screen.findByRole('heading', { name: 'Order HD-SAMPLE-0002' });
    expect(screen.queryByRole('link', { name: 'Damage case' })).toBeNull();
    expect(screen.getByText(/Damage case: none for this order/)).toBeInTheDocument();
  });

  it('links Damage case to the latest case when one exists', async () => {
    setup({ '/orders/o2': jsonResponse({ ...ORDER, damage_cases: [{ id: 'c1', reference: 'HD-CASE-1', status: 'submitted' }] }) });
    expect(await screen.findByRole('link', { name: 'Damage case' })).toHaveAttribute('href', '/care/cases/c1');
  });

  it('shows the partial-failure panel and still shows the other panels', async () => {
    setup({ '/orders/o2/asset': jsonResponse({ ...ASSET, service_reference: { status: 'unavailable', code: 'SERVICE_MANAGEMENT_UNAVAILABLE' } }) });
    expect(await screen.findByText('Some details are not available right now')).toBeInTheDocument();
    expect(screen.getByText('Reference: SERVICE_MANAGEMENT_UNAVAILABLE')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Order summary' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Asset record' })).toBeInTheDocument();
  });

  it('shows the no-access panel on 403', async () => {
    setup({ '/orders/o2': jsonResponse({ detail: 'FORBIDDEN' }, 403) });
    expect(await screen.findByText('You do not have access to this page')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Go to your home page' })).toHaveAttribute('href');
  });
});
