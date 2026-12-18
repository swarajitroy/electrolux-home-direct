import type { FilterCounts, OfferFilter } from '../../types';
import './shopper.css';

const CHIPS: { value: OfferFilter; label: string }[] = [
  { value: 'all', label: 'All' },
  { value: 'fits_space', label: 'Fits my space' },
  { value: 'compact', label: 'Compact' },
];

interface Props {
  counts: FilterCounts;
  active: OfferFilter;
  disabled?: boolean;
  onSelect: (filter: OfferFilter) => void;
}

/** Counts are the server's `filter_counts`; selecting a chip asks the server again. */
export function OfferFilterChips({ counts, active, disabled, onSelect }: Props) {
  return (
    <>
      <p className="sh-sm" id="filter-label">Filter appliances</p>
      <ul className="sh-chips" aria-labelledby="filter-label">
        {CHIPS.map((c) => (
          <li key={c.value}>
            <button type="button" className="sh-fchip" aria-pressed={active === c.value} disabled={disabled} onClick={() => onSelect(c.value)}>
              {c.label} ({counts[c.value]})
            </button>
          </li>
        ))}
      </ul>
    </>
  );
}
