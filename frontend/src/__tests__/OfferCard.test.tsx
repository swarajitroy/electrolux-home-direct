import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import { OfferCard, attributeBullets } from '../components/shopper/OfferCard';
import type { Offer } from '../types';

const base: Offer = {
  sku: 'A',
  name: 'Fridge A',
  model_reference: 'EHD-A',
  category: 'fridge',
  size_class: 'large',
  attributes: { compact: false, capacity_litres: 360 },
  price_minor: 129900,
  currency: 'EUR',
  fits_space: true,
  earliest_window: { id: 'w', starts_at: '2030-03-14T10:00:00Z', ends_at: '2030-03-14T12:00:00Z' },
};

function setup(offer: Offer) {
  const onChooseWindow = vi.fn();
  const onCheckFit = vi.fn();
  render(
    <MemoryRouter>
      <OfferCard offer={offer} locale="en-GB" onChooseWindow={onChooseWindow} onCheckFit={onCheckFit} />
    </MemoryRouter>,
  );
  return { onChooseWindow, onCheckFit };
}

describe('OfferCard', () => {
  it('renders model reference, name, price from the server value and the earliest window', () => {
    setup(base);
    expect(screen.getByText('Model reference: EHD-A')).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Fridge A' })).toBeInTheDocument();
    expect(screen.getByText(/Price: .*1,299\.00/)).toBeInTheDocument();
    expect(screen.getByText(/Earliest delivery window:/).parentElement).toHaveTextContent('From live delivery capacity for your postcode.');
    expect(screen.queryByText('New')).not.toBeInTheDocument();
  });

  it('lists only true flags and plain attribute values as bullets', () => {
    expect(attributeBullets({ compact: false, capacity_litres: 360, quiet: true, is_new: true })).toEqual(['Capacity litres: 360', 'Quiet']);
  });

  it('shows the NEW badge when the product says so', () => {
    setup({ ...base, attributes: { is_new: true } });
    expect(screen.getByText('New')).toBeInTheDocument();
  });

  it('gives accessible names that include the product and fires the callbacks', async () => {
    const { onChooseWindow, onCheckFit } = setup(base);
    const user = userEvent.setup();
    await user.click(screen.getByRole('button', { name: 'Choose delivery window for Fridge A' }));
    await user.click(screen.getByRole('button', { name: 'Check fit for Fridge A' }));
    expect(onChooseWindow).toHaveBeenCalledWith(base);
    expect(onCheckFit).toHaveBeenCalledWith(base);
  });

  it('makes no estimate when there is no window and offers See delivery options', () => {
    setup({ ...base, earliest_window: null });
    expect(screen.getByText(/No delivery window is available for this product right now. We make no estimate./)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'See delivery options for Fridge A' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Choose delivery window/ })).not.toBeInTheDocument();
  });
});
