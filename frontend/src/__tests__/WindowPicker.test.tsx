import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { WindowPicker } from '../components/shopper/WindowPicker';
import type { CapacityWindow } from '../types';

// Deliberately not in chronological order: the picker must keep the server's order.
const windows: CapacityWindow[] = [
  { id: 'b', starts_at: '2030-03-14T14:00:00Z', ends_at: '2030-03-14T16:00:00Z' },
  { id: 'a', starts_at: '2030-03-14T10:00:00Z', ends_at: '2030-03-14T12:00:00Z' },
  { id: 'c', starts_at: '2030-03-15T10:00:00Z', ends_at: '2030-03-15T12:00:00Z' },
];

describe('WindowPicker', () => {
  it('groups windows by date as radios and chooses none by default', () => {
    render(<WindowPicker windows={windows} chosenId={null} locale="en-GB" includes="Delivery only." onChoose={() => undefined} />);
    expect(screen.getByRole('group', { name: 'Choose a delivery window' })).toBeInTheDocument();
    expect(screen.getByText('Earliest first. No window is chosen for you.')).toBeInTheDocument();
    const radios = screen.getAllByRole('radio');
    expect(radios).toHaveLength(3);
    radios.forEach((r) => expect(r).not.toBeChecked());
    expect(screen.getAllByRole('heading', { level: 3 })).toHaveLength(2);
    const firstDay = screen.getAllByRole('group').find((g) => g.getAttribute('aria-label')?.length);
    expect(firstDay).toBeDefined();
    expect(within(firstDay as HTMLElement).getAllByRole('radio')).toHaveLength(2);
  });

  it('keeps the order the server returned and does not recompute anything', () => {
    render(<WindowPicker windows={windows} chosenId={null} locale="en-GB" includes="x" onChoose={() => undefined} />);
    const values = screen.getAllByRole('radio').map((r) => (r as HTMLInputElement).value);
    expect(values).toEqual(['b', 'a', 'c']);
  });

  it('marks the chosen window and reports a choice', async () => {
    const onChoose = vi.fn();
    render(<WindowPicker windows={windows} chosenId="a" locale="en-GB" includes="Includes installation." onChoose={onChoose} />);
    const radios = screen.getAllByRole('radio') as HTMLInputElement[];
    expect(radios.find((r) => r.value === 'a')).toBeChecked();
    await userEvent.setup().click(radios.find((r) => r.value === 'c') as HTMLInputElement);
    expect(onChoose).toHaveBeenCalledWith(windows[2]);
    expect(screen.getAllByText('Includes installation.')).toHaveLength(3);
  });
});
