import { screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Route, Routes } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import CareCasePage from '../pages/CareCasePage';
import { setToken } from '../lib/api-client';
import { jsonResponse, renderApp } from './render';
import { mockApi } from './shared-fixtures';

const tree = (
  <Routes>
    <Route path="/care/cases/:caseId" element={<CareCasePage />} />
  </Routes>
);

const CASE = { id: 'c1', reference: 'HD-CASE-SEED0001', order_line_id: 'l1', order_reference: 'HD-SAMPLE-0002', item_name: 'Fridge freezer', case_type: 'damage', reason: 'damaged', status: 'submitted', channel: 'care', photo_count: 0, created_at: '2030-03-15T11:20:00Z' };
const DECISION = {
  decision_id: 'd1', case_id: 'c1', case_reference: 'HD-CASE-SEED0001', case_status: 'evaluated', rule_id: 'statutory-damaged', rule_version: 'v7', rule_version_id: 'rv', input_hash: 'hash-1',
  outcome: 'remedy_eligible', fee_minor: 0, currency: 'EUR', explanation: 'Server says eligible.', channel: 'care', decided_at: '2030-03-15T11:21:00Z', execution_available: false,
};

describe('CareCasePage', () => {
  it('shows the case record, context and information-only statement', async () => {
    setToken('t');
    mockApi((url) => (url.endsWith('/damage-cases/c1') ? jsonResponse(CASE) : undefined));
    renderApp(tree, '/care/cases/c1');
    expect(await screen.findByRole('heading', { name: 'Case HD-CASE-SEED0001' })).toBeInTheDocument();
    expect(screen.getByText('Context shared by the customer')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Case record' })).toBeInTheDocument();
    expect(screen.getByText('Care (taken on behalf of the customer)')).toBeInTheDocument();
    expect(screen.getByText('This decision is information only. No remedy can be started from this screen.')).toBeInTheDocument();
  });

  it('loads the decision with the care channel and shows technical details without remedy controls', async () => {
    setToken('t');
    const spy = mockApi((url) => {
      if (url.endsWith('/damage-cases/c1')) return jsonResponse(CASE);
      if (url.endsWith('/evaluations')) return jsonResponse(DECISION, 201);
      return undefined;
    });
    const user = userEvent.setup();
    renderApp(tree, '/care/cases/c1');
    await user.click(await screen.findByRole('button', { name: 'Check the decision' }));
    expect(await screen.findByText('Your report is eligible for a remedy')).toBeInTheDocument();
    const post = spy.mock.calls.find(([u]) => String(u).endsWith('/evaluations'));
    expect(JSON.parse(String(post?.[1]?.body))).toEqual({ channel: 'care' });
    expect(screen.getByText('Rule ID')).toBeInTheDocument();
    expect(screen.getByText('statutory-damaged', { selector: 'dd' })).toBeInTheDocument();
    expect(screen.getByText('Correlation reference')).toBeInTheDocument();
    expect(screen.getByText('Explain this to the customer')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /remedy|schedul|confirm|arrange|fee|override/i })).not.toBeInTheDocument();
  });

  it('shows the staff reference when the precondition fails', async () => {
    setToken('t');
    mockApi((url) => {
      if (url.endsWith('/damage-cases/c1')) return jsonResponse(CASE);
      if (url.endsWith('/evaluations')) return jsonResponse({ detail: { code: 'POLICY_PRECONDITION_FAILED' } }, 409);
      return undefined;
    });
    const user = userEvent.setup();
    renderApp(tree, '/care/cases/c1');
    await user.click(await screen.findByRole('button', { name: 'Check the decision' }));
    expect(await screen.findByText(/POLICY_PRECONDITION_FAILED \(shown to staff only\)/)).toBeInTheDocument();
  });

  it('shows a not found message', async () => {
    setToken('t');
    mockApi(() => jsonResponse({ detail: 'NOT_FOUND' }, 404));
    renderApp(tree, '/care/cases/c1');
    expect(await screen.findByText('We could not find this case.')).toBeInTheDocument();
  });
});
