import { formatDateTime } from '../../lib/format';
import type { DamageCase } from '../../types';
import { Chip } from '../order/Chip';
import '../order/order.css';

interface Props {
  damageCase: DamageCase;
  locale: string;
  /** Customer: a link to the decision on the same page. */
  decisionHref?: string;
}

/** "Report received" confirmation with the case reference, item, time and photo count. */
export function ReportReceivedPanel({ damageCase, locale, decisionHref }: Props) {
  return (
    <section id="received" aria-labelledby="rec-h">
      <h2 id="rec-h" tabIndex={-1}>We have your report</h2>
      <p role="status" className="sh-sm">Your report was received. Case {damageCase.reference}.</p>
      <div className="notice notice-success">
        <span className="icon-dot" aria-hidden="true">{'\u2713'}</span>
        <div className="flex-1">
          <p className="notice-title"><Chip tone="ok">Report received</Chip> We have your report</p>
          <dl className="od-rec">
            <div><dt>Case ID</dt><dd>{damageCase.reference}</dd></div>
            <div><dt>Item</dt><dd>{damageCase.item_name}</dd></div>
            <div><dt>Received</dt><dd>{formatDateTime(damageCase.created_at, locale)}</dd></div>
            <div><dt>Photos</dt><dd>{damageCase.photo_count === 1 ? '1 photo' : `${damageCase.photo_count} photos`}</dd></div>
          </dl>
          <p>
            This report now appears in your order timeline.{' '}
            <a href="#decision-h">See the decision</a>
          </p>
        </div>
      </div>
      <div className="od-actions">
        {decisionHref && <a className="btn btn-primary" href={decisionHref}>View case</a>}
        <a className="btn" href="#help">Contact support</a>
      </div>
    </section>
  );
}
