import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import DamageReportPage from '../pages/DamageReportPage';
import { setToken } from '../lib/api-client';
import { jsonResponse, renderApp } from './render';
import { mockApi } from './shared-fixtures';

const tree = (
  <Routes>
    <Route path="/orders/:orderId/report-damage" element={<DamageReportPage />} />
  </Routes>
);

const ORDER = {
  id: 'o1', reference: 'HD-SAMPLE-0002', status: 'delivered', payment_status: 'captured', total_minor: 100, currency: 'EUR', created_at: '2030-03-13T09:47:00Z',
  booking: null, services: {}, fit_result: null, timeline: [], damage_cases: [],
  item: { order_line_id: 'l1', sku: 'FRIDGE-FF-600', category: 'refrigeration', price_minor: 100, serial_number: null },
};
const CASE = { id: 'c1', reference: 'HD-CASE-NEW1', order_line_id: 'l1', order_reference: 'HD-SAMPLE-0002', item_name: 'Fridge freezer', case_type: 'damage', reason: 'damaged', status: 'submitted', channel: 'web', photo_count: 1, created_at: '2030-03-15T11:20:00Z' };
const DECISION = {
  decision_id: 'd1', case_id: 'c1', case_reference: 'HD-CASE-NEW1', case_status: 'evaluated', rule_id: 'statutory-damaged', rule_version: 'v7', rule_version_id: 'rv', input_hash: 'h',
  outcome: 'remedy_eligible', fee_minor: 0, currency: 'EUR', explanation: 'Server says eligible.', channel: 'web', decided_at: '2030-03-15T11:21:00Z', execution_available: false,
};

function setup(evaluate: () => Response, order = ORDER) {
  setToken('t');
  const spy = mockApi((url, init) => {
    if (url.endsWith('/evidence/uploads')) return jsonResponse({ reference: 'ev-1', media_type: 'image/png', size_bytes: 3, sha256: 'x' }, 201);
    if (url.endsWith('/damage-cases') && init?.method === 'POST') return jsonResponse(CASE, 201);
    if (url.endsWith('/evaluations')) return evaluate();
    if (url.endsWith('/orders/o1')) return jsonResponse(order);
    return undefined;
  });
  return spy;
}

async function report(user: ReturnType<typeof userEvent.setup>) {
  await screen.findByRole('heading', { name: 'Report damage to a delivered item' });
  await user.upload(screen.getByLabelText('Photo files'), new File(['abc'], 'dent.png', { type: 'image/png' }));
  await screen.findByText('Uploaded');
  await user.click(screen.getByRole('button', { name: 'Submit damage report' }));
}

describe('DamageReportPage', () => {
  it('shows order context and requires a photo', async () => {
    setup(() => jsonResponse(DECISION, 201));
    const user = userEvent.setup();
    renderApp(tree, '/orders/o1/report-damage');
    expect(await screen.findByText('Not sent yet')).toBeInTheDocument();
    expect(screen.getAllByText('Only a delivered item can be reported.').length).toBeGreaterThan(0);
    await user.click(screen.getByRole('button', { name: 'Submit damage report' }));
    expect(await screen.findByText(/add at least one photo of the damage/)).toBeInTheDocument();
  });

  it('uploads a photo, submits with an Idempotency-Key and shows the received panel', async () => {
    const spy = setup(() => jsonResponse(DECISION, 201));
    const user = userEvent.setup();
    renderApp(tree, '/orders/o1/report-damage');
    await report(user);
    expect(await screen.findByText('Report received')).toBeInTheDocument();
    expect(screen.getAllByText('HD-CASE-NEW1').length).toBeGreaterThan(0);
    expect(screen.getByText('1 photo')).toBeInTheDocument();
    const post = spy.mock.calls.find(([u, i]) => String(u).endsWith('/damage-cases') && i?.method === 'POST');
    expect((post?.[1]?.headers as Record<string, string>)['Idempotency-Key']).toBeTruthy();
    expect(JSON.parse(String(post?.[1]?.body)).photo_references).toEqual(['ev-1']);
  });

  it('requests the decision and shows the server outcome with no remedy control', async () => {
    setup(() => jsonResponse(DECISION, 201));
    const user = userEvent.setup();
    renderApp(tree, '/orders/o1/report-damage');
    await report(user);
    await user.click(await screen.findByRole('button', { name: 'See the decision' }));
    expect(await screen.findByText('Your report is eligible for a remedy')).toBeInTheDocument();
    expect(screen.getByText('Server says eligible.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /remedy|schedul|confirm|arrange/i })).not.toBeInTheDocument();
  });

  it('shows the pending state on a server failure without guessing', async () => {
    setup(() => jsonResponse({ detail: 'INTERNAL_ERROR' }, 500));
    const user = userEvent.setup();
    renderApp(tree, '/orders/o1/report-damage');
    await report(user);
    await user.click(await screen.findByRole('button', { name: 'See the decision' }));
    expect(await screen.findByText('We could not complete the check', { selector: 'p.notice-title' })).toBeInTheDocument();
    expect(screen.queryByText('Your report is eligible for a remedy')).not.toBeInTheDocument();
  });

  it('hides the staff reference on a precondition failure for a customer', async () => {
    setup(() => jsonResponse({ detail: { code: 'POLICY_PRECONDITION_FAILED' } }, 409));
    const user = userEvent.setup();
    renderApp(tree, '/orders/o1/report-damage');
    await report(user);
    await user.click(await screen.findByRole('button', { name: 'See the decision' }));
    expect(await screen.findByText('This report cannot be checked yet')).toBeInTheDocument();
    expect(screen.queryByText(/POLICY_PRECONDITION_FAILED/)).not.toBeInTheDocument();
  });

  it('offers care help when an upload fails', async () => {
    setToken('t');
    mockApi((url) => {
      if (url.endsWith('/evidence/uploads')) return jsonResponse({ detail: 'UNSUPPORTED' }, 415);
      if (url.endsWith('/orders/o1')) return jsonResponse(ORDER);
      return undefined;
    });
    const user = userEvent.setup();
    renderApp(tree, '/orders/o1/report-damage');
    await screen.findByRole('heading', { name: 'Report damage to a delivered item' });
    await user.upload(screen.getByLabelText('Photo files'), new File(['abc'], 'dent.png', { type: 'image/png' }));
    await waitFor(() => expect(screen.getByText('Your photos did not upload')).toBeInTheDocument());
    expect(screen.getByRole('link', { name: 'Ask our team to help' })).toBeInTheDocument();
  });

  it('explains when the order is not delivered', async () => {
    setup(() => jsonResponse(DECISION, 201), { ...ORDER, status: 'dispatched' });
    renderApp(tree, '/orders/o1/report-damage');
    expect(await screen.findByText(/This order has not been delivered yet/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Submit damage report' })).not.toBeInTheDocument();
  });
});
