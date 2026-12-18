import { formatDateTime } from '../../lib/format';
import type { DamageCase, PolicyDecision } from '../../types';
import { Chip } from '../order/Chip';
import '../order/order.css';

const STATUS: Record<string, string> = {
  submitted: 'Report received',
  evaluated: 'Decision ready',
  evaluation_failed: 'Decision pending',
};

interface Props {
  damageCase: DamageCase;
  decision: PolicyDecision | null;
  locale: string;
}

/** Care view of the case record. Read-only: care cannot change a fee, an outcome or a rule. */
export function CaseRecordPanel({ damageCase, decision, locale }: Props) {
  const ready = damageCase.status === 'evaluated' || decision !== null;
  const label = STATUS[damageCase.status] ?? damageCase.status;
  return (
    <div className="panel">
      <h3 className="panel-head">Case record</h3>
      <div className="panel-body">
        <dl className="od-rec">
          <div><dt>Case ID</dt><dd>{damageCase.reference}</dd></div>
          <div><dt>Item</dt><dd>{damageCase.item_name}</dd></div>
          <div><dt>Reported</dt><dd>{formatDateTime(damageCase.created_at, locale)}</dd></div>
          <div><dt>Reason</dt><dd>{damageCase.reason === 'damaged' ? 'Damaged' : damageCase.reason}</dd></div>
          <div><dt>Photos</dt><dd>{damageCase.photo_count}</dd></div>
          <div><dt>Channel</dt><dd>{damageCase.channel === 'care' ? 'Care (taken on behalf of the customer)' : 'Web (reported by the customer)'}</dd></div>
          <div><dt>Case status</dt><dd><Chip tone={ready ? 'ok' : 'prog'}>{ready && !STATUS[damageCase.status] ? 'Decision ready' : label}</Chip></dd></div>
        </dl>
        {decision && (
          <>
            <details className="od-disc">
              <summary>Technical details</summary>
              <div>
                <dl className="od-rec">
                  <div><dt>Rule ID</dt><dd>{decision.rule_id}</dd></div>
                  <div><dt>Rule version</dt><dd>{decision.rule_version}</dd></div>
                  <div><dt>Channel</dt><dd>{decision.channel}</dd></div>
                  <div><dt>Evaluation time</dt><dd>{formatDateTime(decision.decided_at, locale)}</dd></div>
                  <div><dt>Correlation reference</dt><dd>{decision.input_hash}</dd></div>
                </dl>
              </div>
            </details>
            <details className="od-disc">
              <summary>Explain this to the customer</summary>
              <div>
                <p>
                  {decision.explanation} This is a decision only; nothing has been arranged. Case ID to quote: {decision.case_reference}.
                </p>
              </div>
            </details>
          </>
        )}
        <p className="notice"><strong>This decision is information only. No remedy can be started from this screen.</strong></p>
        <details className="od-disc">
          <summary>History</summary>
          <div>
            <ol className="od-timeline">
              {decision && (
                <li className="done"><span className="ev">Decision ready</span><br /><span className="sh-cap">{formatDateTime(decision.decided_at, locale)} · system</span></li>
              )}
              <li className="done"><span className="ev">Damage report received</span><br /><span className="sh-cap">{formatDateTime(damageCase.created_at, locale)} · {damageCase.channel === 'care' ? 'care agent' : 'customer'}</span></li>
            </ol>
          </div>
        </details>
      </div>
    </div>
  );
}
