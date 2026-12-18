import { useState } from 'react';
import { formatDateTime, formatMoney } from '../../lib/format';
import type { CheckoutQuote } from '../../types';
import { WhyThisFeeDialog } from './WhyThisFeeDialog';
import './shopper.css';

interface Props {
  quote: CheckoutQuote;
  applianceName: string;
  modelReference: string;
  windowText: string;
  confirmedAt: string | null;
  locale: string;
}

/** Every amount is displayed exactly as the quote returned it. Nothing is added up here. */
export function OrderSummaryPanel({ quote, applianceName, modelReference, windowText, confirmedAt, locale }: Props) {
  const [open, setOpen] = useState(false);
  const a = quote.amounts;
  const money = (m: number) => formatMoney(m, a.currency, locale);
  return (
    <aside className="sh-summary" aria-labelledby="ps-h">
      <h2 id="ps-h">Your order</h2>
      <div className="sb">
        {confirmedAt && <p role="status" className="sh-cap">Price confirmed for your postcode. Last confirmed {formatDateTime(confirmedAt, locale)}.</p>}
        <div className="sh-row">
          <span>{applianceName}<br /><span className="sh-cap">Model reference: {modelReference}</span></span>
          <span className="amt">{money(a.appliance_minor)}</span>
        </div>
        {quote.services.installation && <div className="sh-row"><span>Installation</span><span className="amt">{money(a.installation_minor)}</span></div>}
        {quote.services.haul_away && <div className="sh-row"><span>Haul-away of your old appliance</span><span className="amt">{money(a.haul_away_minor)}</span></div>}
        <div className="sh-row">
          <span>
            Delivery fee<br /><span className="sh-cap">Charged for this postcode and size class.</span>{' '}
            <button type="button" className="sh-linkbtn" aria-haspopup="dialog" onClick={() => setOpen(true)}>Why this fee</button>
          </span>
          <span className="amt">{money(a.delivery_fee_minor)}</span>
        </div>
        <div className="sh-row"><span>Delivery window</span><span className="amt">{windowText}</span></div>
        <div className="sh-row sh-total"><span>Total</span><span className="amt">{money(a.total_minor)}</span></div>
      </div>
      {open && <WhyThisFeeDialog amount={money(a.delivery_fee_minor)} explanation={quote.fee_explanation} onClose={() => setOpen(false)} />}
    </aside>
  );
}
