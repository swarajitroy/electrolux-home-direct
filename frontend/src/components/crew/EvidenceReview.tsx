import { HAUL_LABEL, PaymentBadge, StatusBadge } from './StatusBadge';
import type { EvidenceValues } from './EvidenceForm';
import './crew.css';

export type ReviewOutcome =
  | { kind: 'none' }
  | { kind: 'recorded'; paymentStatus: string | null }
  | { kind: 'incomplete'; missing: string[] }
  | { kind: 'error'; code: string };

interface Props {
  values: EvidenceValues;
  sending: boolean;
  outcome: ReviewOutcome;
  onSend: () => void;
  onEdit: () => void;
}

const MISSING_TEXT: Record<string, string> = {
  photos: 'photo',
  signature: 'signature',
  haul_away_status: 'collection status',
  haul_away_reason: 'reason for not collecting',
};

export function EvidenceReview({ values, sending, outcome, onSend, onEdit }: Props) {
  const recorded = outcome.kind === 'recorded';
  return (
    <section id="review" aria-labelledby="rev-h" className="cw-section">
      <h2 id="rev-h">Check before you send: evidence</h2>
      <dl className="cw-rec">
        <div><dt>Photos</dt><dd>{values.photoReferences.length} {values.photoReferences.length === 1 ? 'photo' : 'photos'}</dd></div>
        <div>
          <dt>Signature</dt>
          <dd>{values.signatureReference ? <StatusBadge tone="ok">Captured</StatusBadge> : <StatusBadge tone="attn">Missing</StatusBadge>}</dd>
        </div>
        <div>
          <dt>Haul-away status</dt>
          <dd>{HAUL_LABEL[values.haulAwayStatus]}{values.haulAwayReason ? ` (${values.haulAwayReason})` : ''}</dd>
        </div>
      </dl>
      {!recorded && (
        <div className="actions">
          <button type="button" className="btn btn-primary" disabled={sending} onClick={onSend}>{sending ? 'Sending…' : 'Send'}</button>
          <button type="button" className="btn" disabled={sending} onClick={onEdit}>Edit</button>
        </div>
      )}
      {outcome.kind === 'recorded' && (
        <div className="notice notice-success" role="status">
          <span className="icon-dot" aria-hidden="true">{'\u2713'}</span>
          <div className="flex-1">
            <p className="notice-title">Delivery recorded</p>
            <p>
              All required evidence was received. Payment is taken at the event our system names; no action is needed from you.{' '}
              {outcome.paymentStatus ? <PaymentBadge status={outcome.paymentStatus} /> : null}
            </p>
          </div>
        </div>
      )}
      {outcome.kind === 'incomplete' && (
        <div className="notice notice-error" role="alert">
          <span className="icon-dot" aria-hidden="true">!</span>
          <div className="flex-1">
            <p className="notice-title"><StatusBadge tone="attn">Needs attention</StatusBadge> Evidence is incomplete</p>
            <p>
              Evidence is incomplete: add the {outcome.missing.map((m) => MISSING_TEXT[m] ?? m).join(', ')}. The delivery is not recorded as complete.
            </p>
            <ul>
              {outcome.missing.map((m) => <li key={m}>Missing: {MISSING_TEXT[m] ?? m}</li>)}
            </ul>
            <p className="cw-cap">Reference: EVIDENCE_INCOMPLETE</p>
          </div>
        </div>
      )}
      {outcome.kind === 'error' && (
        <div className="notice notice-error" role="alert">
          <span className="icon-dot" aria-hidden="true">!</span>
          <div className="flex-1">
            <p className="notice-title">The delivery was not recorded</p>
            <p>Nothing was changed. Try again, or report a problem.</p>
            <p className="cw-cap">Reference: {outcome.code}</p>
          </div>
        </div>
      )}
    </section>
  );
}
