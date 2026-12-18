import type { Offer } from '../../types';
import { formatMoney, formatWindow } from '../../lib/format';
import { Button } from '../ui/Button';
import './shopper.css';

interface Props {
  offer: Offer;
  locale: string;
  onChooseWindow: (offer: Offer) => void;
  onCheckFit: (offer: Offer) => void;
}

function humanise(key: string): string {
  const s = key.replace(/_/g, ' ');
  return s.charAt(0).toUpperCase() + s.slice(1);
}

/** Bullets come from the product attributes as supplied; booleans are shown only when true. */
export function attributeBullets(attributes: Record<string, unknown>): string[] {
  const out: string[] = [];
  for (const [key, value] of Object.entries(attributes)) {
    if (key === 'is_new') continue;
    if (value === true) out.push(humanise(key));
    else if (typeof value === 'string' || typeof value === 'number') out.push(`${humanise(key)}: ${value}`);
  }
  return out;
}

export function OfferCard({ offer, locale, onChooseWindow, onCheckFit }: Props) {
  const headingId = `offer-${offer.sku}`;
  const win = offer.earliest_window;
  const bullets = attributeBullets(offer.attributes);
  const isNew = offer.attributes.is_new === true;
  return (
    <article className="sh-offer" aria-labelledby={headingId}>
      <div className="sh-photo" role="img" aria-label={`Product photo: ${offer.name}`}>Product photo on white</div>
      {isNew && <span className="sh-badge">New</span>}
      <span className="sh-ref">Model reference: {offer.model_reference}</span>
      <h3 id={headingId} className="h3">{offer.name}</h3>
      {bullets.length > 0 && (
        <ul className="sh-sm">
          {bullets.map((b) => <li key={b}>{b}</li>)}
        </ul>
      )}
      <p className="sh-price">Price: {formatMoney(offer.price_minor, offer.currency, locale)}</p>
      <p className="sh-sm">
        <strong>Earliest delivery window:</strong>{' '}
        {win
          ? `${formatWindow(win.starts_at, win.ends_at, locale)}. From live delivery capacity for your postcode.`
          : 'No delivery window is available for this product right now. We make no estimate.'}
      </p>
      <div className="actions">
        <Button variant="primary" onClick={() => onChooseWindow(offer)} aria-label={`${win ? 'Choose delivery window' : 'See delivery options'} for ${offer.name}`}>
          {win ? 'Choose delivery window' : 'See delivery options'}
        </Button>
        <Button onClick={() => onCheckFit(offer)} aria-label={`Check fit for ${offer.name}`}>Check fit</Button>
      </div>
    </article>
  );
}
