import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { Route, Routes } from 'react-router-dom';
import CrewJobPage from '../pages/CrewJobPage';
import { jsonResponse, renderApp } from './render';
import { mockApi } from './shared-fixtures';

const CREW = { id: 2, email: 'c@x.test', display_name: 'Crew', role: 'crew' };

const SHEET = {
  order_id: 'o1', order_reference: 'HD-SAMPLE-0001', order_line_ids: ['l1'], order_status: 'job_sheet_issued', current_version: 2, current_status: 'sent',
  versions: [{
    id: 'v2', version: 2, status: 'sent', created_at: '2030-03-13T10:05:00Z',
    payload: {
      order_reference: 'HD-SAMPLE-0001', job_type: 'delivery', appliance: { order_line_id: 'l1', sku: 'FRIDGE-FF-600', category: 'refrigeration' },
      window: { starts_at: '2030-03-14T10:00:00Z', ends_at: '2030-03-14T12:00:00Z' }, services: { installation: true, haul_away: true },
      fit: { result: 'fits_with_kit', cutout_mm: { width: 600, height: 850, depth: 600 } }, access: { doorway_width_mm: 760, has_stairs: false, has_lift: false },
    },
  }],
  history: [{ version: 2, status: 'sent', created_at: '2030-03-13T10:05:00Z', changed_fields: ['fit'] }],
};

function order(status: string) {
  return { id: 'o1', reference: 'HD-SAMPLE-0001', status, payment_status: 'authorized', total_minor: 100, currency: 'EUR', created_at: '2030-03-13T09:00:00Z',
    booking: null, services: {}, fit_result: null, item: { order_line_id: 'l1', sku: 'FRIDGE-FF-600', category: 'refrigeration', price_minor: 100, serial_number: null } };
}

function setup(status: string, extra?: (url: string, init?: RequestInit) => Response | undefined) {
  sessionStorage.setItem('hd.token', 't');
  const spy = mockApi((url, init) => {
    const custom = extra?.(url, init);
    if (custom) return custom;
    if (url.endsWith('/auth/me')) return jsonResponse(CREW);
    if (url.endsWith('/orders/o1')) return jsonResponse(order(status));
    if (url.endsWith('/orders/o1/job-sheet')) return jsonResponse(SHEET);
    return undefined;
  });
  renderApp(<Routes><Route path="/crew/jobs/:orderId" element={<CrewJobPage />} /></Routes>, '/crew/jobs/o1');
  return spy;
}

describe('CrewJobPage', () => {
  afterEach(() => vi.restoreAllMocks());

  it('shows the job sheet from the backend and the dispatch scan as the next action', async () => {
    setup('job_sheet_issued');
    expect(await screen.findByText('Ready for the crew')).toBeInTheDocument();
    expect(screen.getByText(/Version 2 of the job sheet/)).toBeInTheDocument();
    expect(screen.getByText('Fits with kit')).toBeInTheDocument();
    expect(screen.getByText(/Cut-out 600 by 850 by 600 mm/)).toBeInTheDocument();
    expect(screen.getByText('One action at a time. The next action is the dispatch scan.')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: '1. Dispatch scan' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Scan serial number' })).toBeInTheDocument();
  });

  it('offers no payment capture control', async () => {
    setup('job_sheet_issued');
    await screen.findByText('Ready for the crew');
    expect(screen.queryByRole('button', { name: /capture|take payment|charge/i })).toBeNull();
  });

  it('records the scan, then shows the evidence step', async () => {
    const user = userEvent.setup();
    let dispatched = false;
    setup('job_sheet_issued', (url, init) => {
      if (url.endsWith('/orders/o1/dispatch-scans') && init?.method === 'POST') {
        dispatched = true;
        return jsonResponse({ order_id: 'o1', order_reference: 'HD-SAMPLE-0001', order_status: 'dispatched', order_line_id: 'l1', serial_number: 'SAMPLE-SN-4471', asset_id: 'a1', asset_registration_status: 'registration_pending', capture_requested: false, idempotent_replay: false }, 201);
      }
      return undefined;
    });
    await user.type(await screen.findByLabelText('Serial number of the appliance'), 'SAMPLE-SN-4471');
    await user.click(screen.getByRole('button', { name: 'Scan serial number' }));
    await user.click(screen.getByRole('button', { name: 'Send' }));
    expect(await screen.findByRole('heading', { name: '2. Delivery evidence' })).toBeInTheDocument();
    expect(dispatched).toBe(true);
    expect(screen.getByRole('button', { name: 'Take photo' })).toBeInTheDocument();
  });

  it('shows EVIDENCE_INCOMPLETE with the missing items and does not say recorded', async () => {
    const user = userEvent.setup();
    setup('dispatched', (url, init) => {
      if (url.endsWith('/delivery-evidence') && init?.method === 'POST') {
        return jsonResponse({ detail: { code: 'EVIDENCE_INCOMPLETE', missing: ['signature'] } }, 409);
      }
      return undefined;
    });
    await user.click(await screen.findByRole('button', { name: 'Review evidence' }));
    await user.click(screen.getByRole('button', { name: 'Send' }));
    await waitFor(() => expect(screen.getByText('Evidence is incomplete')).toBeInTheDocument());
    expect(screen.getByText(/add the signature/)).toBeInTheDocument();
    expect(screen.getByText('Reference: EVIDENCE_INCOMPLETE')).toBeInTheDocument();
    expect(screen.queryByText('Delivery recorded')).toBeNull();
  });

  it('shows Delivery recorded with the payment badge after a complete send', async () => {
    const user = userEvent.setup();
    let sent = false;
    setup('dispatched', (url, init) => {
      if (url.endsWith('/delivery-evidence') && init?.method === 'POST') {
        sent = true;
        return jsonResponse({ order_id: 'o1', order_reference: 'HD-SAMPLE-0001', order_status: 'delivered', evidence_id: 'e1', photo_count: 3, signature_captured: true, haul_away_status: 'collected', capture_requested: true, delivery_exception: false, idempotent_replay: false }, 201);
      }
      if (sent && url.endsWith('/orders/o1')) return jsonResponse({ ...order('delivered'), payment_status: 'capture_pending' });
      return undefined;
    });
    await user.click(await screen.findByRole('button', { name: 'Review evidence' }));
    await user.click(screen.getByRole('button', { name: 'Send' }));
    expect(await screen.findByText('Delivery recorded')).toBeInTheDocument();
    expect(screen.getByText(/no action is needed from you/)).toBeInTheDocument();
    expect(screen.getByText('Payment due')).toBeInTheDocument();
  });

  it('shows the support hand-off from Report a problem and saves nothing', async () => {
    const user = userEvent.setup();
    const spy = setup('job_sheet_issued');
    await user.type(await screen.findByLabelText('What went wrong?'), 'Door is blocked');
    await user.click(screen.getByRole('button', { name: 'Send report' }));
    expect(await screen.findByText('Contact support to finish this report')).toBeInTheDocument();
    const posts = spy.mock.calls.filter(([, init]) => init?.method === 'POST');
    expect(posts).toHaveLength(0);
  });
});
