import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it } from 'vitest';
import { OrderSummaryPanel } from '../components/shopper/OrderSummaryPanel';
import { QUOTE } from './shared-fixtures';

function setup(quote = QUOTE) {
  return render(<OrderSummaryPanel quote={quote} applianceName="Fridge freezer" modelReference="M-1" windowText="Thursday 14 March, 10:00 to 12:00" confirmedAt={null} locale="en-GB" />);
}

describe('OrderSummaryPanel', () => {
  it('shows every amount exactly as the quote returned it, with no arithmetic', () => {
    setup();
    const panel = screen.getByRole('complementary', { name: 'Your order' });
    expect(within(panel).getByText('€1,299.00')).toBeInTheDocument();
    expect(within(panel).getByText('€49.00')).toBeInTheDocument();
    expect(within(panel).getByText('€29.00')).toBeInTheDocument();
    expect(within(panel).getByText('€1,377.00')).toBeInTheDocument();
    expect(within(panel).queryByText('Haul-away of your old appliance')).not.toBeInTheDocument();
  });

  it('shows a total the server returned even if it is not the sum of the rows', () => {
    setup({ ...QUOTE, amounts: { ...QUOTE.amounts, total_minor: 100 } });
    expect(screen.getByText('€1.00')).toBeInTheDocument();
  });

  it('opens Why this fee with rule name and version, and returns focus on close', async () => {
    setup();
    const user = userEvent.setup();
    const opener = screen.getByRole('button', { name: 'Why this fee' });
    await user.click(opener);
    const dialog = screen.getByRole('dialog');
    expect(within(dialog).getByRole('heading', { name: 'Why this fee' })).toHaveFocus();
    expect(within(dialog).getByText('Covers delivery to your postcode.')).toBeInTheDocument();
    expect(within(dialog).getByText(/Delivery fee rule, version v3/)).toBeInTheDocument();
    await user.click(within(dialog).getByRole('button', { name: 'Close fee explanation' }));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(opener).toHaveFocus();
  });
});
