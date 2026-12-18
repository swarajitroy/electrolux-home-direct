import type { FitFormValues, FitResultCode } from '../../types';
import './shopper.css';

interface Props {
  result: FitResultCode;
  reasons: string[];
  values: FitFormValues;
}

/** Informational only: a result never blocks the order. Text is shown as the system returned the result code. */
export function FitResultPanel({ result, reasons, values }: Props) {
  return (
    <section id="fit-result" aria-labelledby="fr-h">
      <h2 id="fr-h">Fit result</h2>
      <p className="sh-sm">A result is information only: it never blocks your order.</p>

      {result === 'fits' && (
        <div className="notice notice-success" role="status">
          <span className="icon-dot" aria-hidden="true">{'\u2713'}</span>
          <div className="flex-1">
            <p className="notice-title"><span className="sh-chip">Fits</span> It should fit</p>
            <p>
              Based on the measurements you gave: cut-out {values.width} by {values.height} by {values.depth} mm, door hinges on the {values.hinge || 'chosen'} side, access path {values.doorway} mm.
            </p>
          </div>
        </div>
      )}

      {result === 'fits_with_kit' && (
        <div className="notice" role="status">
          <span className="icon-dot" aria-hidden="true">i</span>
          <div className="flex-1">
            <p className="notice-title"><span className="sh-chip">Fits with kit</span> It should fit with an install kit</p>
            <p>The kit is for the door reversal named by our system. You can add it as an installation service below.</p>
            {reasons.length > 0 && <ul>{reasons.map((r) => <li key={r}>{r}</li>)}</ul>}
          </div>
        </div>
      )}

      {result === 'does_not_fit' && (
        <div className="notice" role="status">
          <span className="icon-dot" aria-hidden="true">!</span>
          <div className="flex-1">
            <p className="notice-title"><span className="sh-chip">May not fit</span> It may not fit this space</p>
            <p>The narrowest doorway width is the measurement that may be a problem:</p>
            <ul>
              <li>Narrowest doorway width: {values.doorway} mm</li>
              {reasons.map((r) => <li key={r}>{r}</li>)}
            </ul>
            <div className="actions">
              <a className="btn btn-primary" href="#addons">Continue anyway</a>
              <a className="btn" href="#cw">Change measurements</a>
            </div>
          </div>
        </div>
      )}

      <p role="status" className="sh-sm">Your fit result is saved with this order line. The delivery crew sees the same result on their job sheet.</p>
    </section>
  );
}
