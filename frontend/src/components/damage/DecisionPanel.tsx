import { formatMoney } from '../../lib/format';
import type { PolicyDecision } from '../../types';
import { Chip } from '../order/Chip';
import { HowWeDecided } from './HowWeDecided';
import '../order/order.css';

interface Props {
  decision: PolicyDecision;
  locale: string;
  /** Customer view shows a link back to the case; the care view omits it. */
  viewCaseHref?: string;
  itemName?: string;
}

/**
 * Informational only (execution_available: false). It renders the outcome, explanation and fee exactly as
 * returned. There is deliberately no remedy, scheduling or confirmation control here.
 */
export function DecisionPanel({ decision, locale, viewCaseHref, itemName }: Props) {
  const eligible = decision.outcome === 'remedy_eligible';
  const fee = decision.fee_minor === 0 ? 'No fee applies.' : formatMoney(decision.fee_minor, decision.currency, locale);
  return (
    <div className="od-decision">
      <h3 className="h3">
        {eligible ? <Chip tone="ok">Eligible for a remedy</Chip> : <Chip tone="info">Not eligible</Chip>}{' '}
        {eligible ? 'Your report is eligible for a remedy' : 'Your report is not eligible for a remedy'}
      </h3>
      <p>{decision.explanation}</p>
      {eligible && <p><strong>What this means:</strong> you are eligible. We have not arranged anything yet.</p>}
      <dl className="od-rec"><div><dt>Fee for this decision</dt><dd>{fee}</dd></div></dl>
      <p className="notice"><strong>This is a decision only. Nothing has been arranged or confirmed.</strong></p>
      <div className="od-actions">
        {viewCaseHref && <a className="btn btn-primary" href={viewCaseHref}>View your case</a>}
        <a className="btn" href="#help">Contact support</a>
      </div>
      <HowWeDecided decision={decision} itemName={itemName} />
      <p className="sh-cap">Rule version {decision.rule_version}</p>
    </div>
  );
}
