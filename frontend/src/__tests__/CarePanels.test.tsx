import { render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { AssetPanel, EvidenceStatusPanel, PaymentStatusPanel } from '../components/care/CarePanels';
import { PaymentBadge, RegistrationBadge } from '../components/crew/StatusBadge';
import type { AssetResponse, EvidenceStatus } from '../types';

const EVIDENCE: EvidenceStatus = { order_id: 'o', order_reference: 'R', order_status: 'delivered', dispatch_serial_status: 'scanned', serial_number: 'SAMPLE-SN-4471', photo_count: 3, signature_captured: true, haul_away_status: 'collected', evidence_complete: true, occurred_at: null };

function asset(status: AssetResponse['asset']['registration_status']): AssetResponse {
  return { asset: { id: 'a', serial_number: 'SAMPLE-SN-4402', product_sku: 'SKU', registration_source: 'Home Direct order', registration_status: status, customer_reference: 'C-1', order_reference: 'R' }, service_reference: { status: 'found', code: 'x' } };
}

describe('CarePanels', () => {
  it('evidence table has serial, photos, signature and haul-away rows, no serial check row without a mismatch', () => {
    render(<EvidenceStatusPanel evidence={EVIDENCE} />);
    const table = screen.getByRole('table');
    for (const row of ['Dispatch serial scan', 'Photos', 'Customer signature', 'Haul-away']) expect(within(table).getByRole('rowheader', { name: row })).toBeInTheDocument();
    expect(within(table).queryByRole('rowheader', { name: 'Serial check' })).toBeNull();
    expect(within(table).getByText('Old unit collected')).toBeInTheDocument();
  });

  it('shows a Needs attention serial check row only when a mismatch is recorded', () => {
    render(<EvidenceStatusPanel evidence={{ ...EVIDENCE, dispatch_serial_status: 'scanned:mismatch' }} />);
    const row = screen.getByRole('rowheader', { name: 'Serial check' }).closest('tr') as HTMLElement;
    expect(within(row).getByText('Needs attention')).toBeInTheDocument();
  });

  it('names the three payment states and has no button', () => {
    const { rerender } = render(<PaymentBadge status="authorized" />);
    expect(screen.getByText('Payment due')).toBeInTheDocument();
    rerender(<PaymentBadge status="captured" />);
    expect(screen.getByText('Paid')).toBeInTheDocument();
    rerender(<PaymentBadge status="capture_failed" />);
    expect(screen.getByText('Payment problem')).toBeInTheDocument();
    render(<PaymentStatusPanel status="captured" />);
    expect(screen.queryByRole('button')).toBeNull();
  });

  it('shows the three registration states', () => {
    const { rerender } = render(<RegistrationBadge status="registered" />);
    expect(screen.getByText('Registered')).toBeInTheDocument();
    rerender(<RegistrationBadge status="registration_pending" />);
    expect(screen.getByText('Registering')).toBeInTheDocument();
    rerender(<RegistrationBadge status="registration_failed" />);
    expect(screen.getByText('Registration problem')).toBeInTheDocument();
  });

  it('asset record shows the fields the backend returned', () => {
    render(<MemoryRouter><AssetPanel asset={asset('registered')} /></MemoryRouter>);
    expect(screen.getByText('SAMPLE-SN-4402')).toBeInTheDocument();
    expect(screen.getByText('Home Direct order')).toBeInTheDocument();
    expect(screen.getByText('C-1')).toBeInTheDocument();
  });
});
