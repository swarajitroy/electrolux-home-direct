import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { AfterDeliveryPanel } from '../components/order/AfterDeliveryPanel';
import type { OrderStatus } from '../types';

const BASE: OrderStatus = {
  order_id: 'o1', order_reference: 'HD-SAMPLE-0002', order_status: 'delivered', delivered_at: '2030-03-14T10:42:00Z',
  collection: { status: 'collected', label: 'Collected' }, asset: { asset_id: 'a1', serial_number: 'SAMPLE-SN-4402', registration_status: 'registered' },
  payment_status: 'captured', payment_label: 'Paid', messages: [], needs_attention: false,
};

function show(status: OrderStatus) {
  return render(<MemoryRouter><AfterDeliveryPanel status={status} reportPath="/orders/o1/report-damage" locale="en-GB" /></MemoryRouter>);
}

describe('AfterDeliveryPanel', () => {
  it('shows delivered, collection, registration and the report link', () => {
    show(BASE);
    expect(screen.getByText('Your appliance was delivered')).toBeInTheDocument();
    expect(screen.getByText('Old unit collected')).toBeInTheDocument();
    expect(screen.getByText(/Your appliance is registered to you/)).toBeInTheDocument();
    expect(screen.getByText('serial SAMPLE-SN-4402')).toBeInTheDocument();
    expect(screen.getByText(/Welcome to My Appliances/)).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Report damage' })).toHaveAttribute('href', '/orders/o1/report-damage');
  });

  it('never mentions a certificate and has no My Appliances link', () => {
    const { container } = show(BASE);
    expect(container.textContent ?? '').not.toMatch(/certificate/i);
    expect(screen.queryByRole('link', { name: /My Appliances/i })).not.toBeInTheDocument();
  });

  it.each([
    ['declined', 'Collection declined'],
    ['exceptioned', 'Collection problem'],
    ['not_requested', 'Not requested'],
  ] as const)('shows %s collection', (state, text) => {
    show({ ...BASE, collection: { status: state, label: text } });
    expect(screen.getByText(text)).toBeInTheDocument();
  });

  it('renders nothing before delivery', () => {
    const { container } = show({ ...BASE, delivered_at: null });
    expect(container).toBeEmptyDOMElement();
  });
});
