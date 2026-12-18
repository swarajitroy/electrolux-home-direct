import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { DecisionPanel } from '../components/damage/DecisionPanel';
import type { PolicyDecision } from '../types';

const BASE: PolicyDecision = {
  decision_id: 'd1', case_id: 'c1', case_reference: 'HD-CASE-SEED0001', case_status: 'evaluated', rule_id: 'statutory-damaged', rule_version: 'v7',
  rule_version_id: 'rv1', input_hash: 'abc', outcome: 'remedy_eligible', fee_minor: 0, currency: 'EUR', explanation: 'Statutory rights apply.',
  channel: 'web', decided_at: '2030-03-14T10:42:00Z', execution_available: false,
};

describe('DecisionPanel', () => {
  it('shows the eligible outcome, fee and statement from the server values', () => {
    render(<DecisionPanel decision={BASE} locale="en-GB" viewCaseHref="#received" />);
    expect(screen.getByText('Your report is eligible for a remedy')).toBeInTheDocument();
    expect(screen.getByText(/We have not arranged anything yet/)).toBeInTheDocument();
    expect(screen.getByText('Statutory rights apply.')).toBeInTheDocument();
    expect(screen.getByText('This is a decision only. Nothing has been arranged or confirmed.')).toBeInTheDocument();
    expect(screen.getByText(/Rule version v7/)).toBeInTheDocument();
  });

  it('shows the not eligible outcome with a server fee', () => {
    render(<DecisionPanel decision={{ ...BASE, outcome: 'ineligible', fee_minor: 1500 }} locale="en-GB" />);
    expect(screen.getByText('Your report is not eligible for a remedy')).toBeInTheDocument();
    expect(screen.getByText(/15\.00/)).toBeInTheDocument();
  });

  it.each(['remedy_eligible', 'ineligible'] as const)('has no remedy, scheduling or confirm buttons for %s', (outcome) => {
    render(<DecisionPanel decision={{ ...BASE, outcome }} locale="en-GB" viewCaseHref="#received" />);
    expect(screen.queryAllByRole('button')).toHaveLength(0);
    const names = screen.getAllByRole('link').map((l) => l.textContent ?? '');
    for (const name of names) expect(name).not.toMatch(/remedy|schedule|confirm|book|refund|replace|collect/i);
    expect(screen.queryByRole('button', { name: /remedy|schedul|confirm|arrange/i })).not.toBeInTheDocument();
  });

  it('explains how it decided', () => {
    render(<DecisionPanel decision={BASE} locale="en-GB" />);
    expect(screen.getByText('How we decided')).toBeInTheDocument();
    expect(screen.getByText(/What rule we applied: statutory-damaged, version v7/)).toBeInTheDocument();
    expect(screen.getByText(/Your legal rights/)).toBeInTheDocument();
    expect(screen.getByText(/If you disagree: contact support and quote case HD-CASE-SEED0001/)).toBeInTheDocument();
  });
});
