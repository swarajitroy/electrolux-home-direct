import { Chip } from './Chip';

const COPY: Record<string, string> = {
  'Payment due': 'We will take the payment as agreed at dispatch or delivery.',
  Paid: 'Your payment was taken.',
  'Payment problem': 'We could not take the payment. We will contact you.',
};

/** Shows only the payment state the server returned. There is no capture control. */
export function PaymentStatusPanel({ label }: { label: string }) {
  const tone = label === 'Paid' ? 'ok' : label === 'Payment problem' ? 'attn' : 'prog';
  return (
    <div className="panel">
      <h3 className="panel-head">Payment status</h3>
      <div className="panel-body">
        <p className="sh-sm">No action is needed from you.</p>
        <ul className="od-checklist">
          <li>
            <span>
              <Chip tone={tone}>{label}</Chip> {COPY[label] ?? ''}
            </span>
            {label === 'Payment problem' && <a href="#help">Contact support</a>}
          </li>
        </ul>
      </div>
    </div>
  );
}
