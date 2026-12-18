import { Link } from 'react-router-dom';
import { formatDateTime, formatMoney, formatWindow } from '../../lib/format';
import type { AssetResponse, EvidenceStatus, FulfilmentOrder } from '../../types';
import { HAUL_LABEL, orderStatusLabel, PaymentBadge, RegistrationBadge, StatusBadge } from '../crew/StatusBadge';
import '../crew/crew.css';

export function OrderSummaryCare({ order, locale }: { order: FulfilmentOrder; locale: string }) {
  const booking = order.booking;
  const services = [order.services?.installation ? 'Installation' : '', order.services?.haul_away ? 'Haul-away' : ''].filter(Boolean).join('; ') || 'Delivery only';
  return (
    <div className="panel">
      <h2 className="panel-head" id="order-h">Order summary</h2>
      <div className="panel-body">
        <p>
          {booking?.status === 'committed' && <StatusBadge tone="ok">Delivery booked</StatusBadge>}
          {booking && booking.status !== 'committed' && <StatusBadge tone="prog">{`Booking ${booking.status}`}</StatusBadge>}{' '}
          <PaymentBadge status={order.payment_status} />
        </p>
        <dl className="cw-rec">
          <div><dt>Order ID</dt><dd>{order.reference}</dd></div>
          <div><dt>Order status</dt><dd>{orderStatusLabel(order.status)}</dd></div>
          <div><dt>Booking</dt><dd>{booking ? (booking.status === 'committed' ? 'Booked (committed)' : booking.status) : 'No booking'}</dd></div>
          <div><dt>Window</dt><dd>{booking ? formatWindow(booking.starts_at, booking.ends_at, locale) : 'Not booked'}</dd></div>
          <div><dt>Services</dt><dd>{services}</dd></div>
          <div><dt>Total paid and due</dt><dd>{formatMoney(order.total_minor, order.currency, locale)}</dd></div>
        </dl>
        {order.timeline && order.timeline.length > 0 && (
          <details className="cw-disc">
            <summary>History</summary>
            <div>
              <ol className="cw-timeline">
                {[...order.timeline].reverse().map((t, i) => (
                  <li key={`${t.name}-${i}`} className="done">
                    <span className="ev">{t.name.replace(/[._]/g, ' ')}</span>
                    <br />
                    <span className="cw-cap">{formatDateTime(t.occurred_at, locale)} · {t.kind === 'audit' ? 'recorded' : 'system'}</span>
                  </li>
                ))}
              </ol>
            </div>
          </details>
        )}
      </div>
    </div>
  );
}

export function EvidenceStatusPanel({ evidence }: { evidence: EvidenceStatus }) {
  const scanned = evidence.dispatch_serial_status.startsWith('scanned');
  const mismatch = evidence.dispatch_serial_status.includes('mismatch');
  return (
    <div className="panel">
      <h2 className="panel-head">Dispatch and delivery evidence</h2>
      <div className="panel-body">
        <table className="cw-table stack">
          <caption>Dispatch and evidence status</caption>
          <thead><tr><th scope="col">Item</th><th scope="col">Detail</th><th scope="col">Status</th></tr></thead>
          <tbody>
            <tr>
              <th scope="row" data-label="Item">Dispatch serial scan</th>
              <td data-label="Detail">{evidence.serial_number ?? 'No serial recorded'}</td>
              <td data-label="Status">{scanned ? <StatusBadge tone="ok">Scan recorded</StatusBadge> : <StatusBadge tone="prog">Not scanned</StatusBadge>}</td>
            </tr>
            {mismatch && (
              <tr>
                <th scope="row" data-label="Item">Serial check</th>
                <td data-label="Detail">Serial does not match this order line</td>
                <td data-label="Status"><StatusBadge tone="attn">Needs attention</StatusBadge></td>
              </tr>
            )}
            <tr>
              <th scope="row" data-label="Item">Photos</th>
              <td data-label="Detail">{evidence.photo_count} {evidence.photo_count === 1 ? 'photo' : 'photos'}</td>
              <td data-label="Status">{evidence.photo_count > 0 ? <StatusBadge tone="ok">Uploaded</StatusBadge> : <StatusBadge tone="prog">Not yet</StatusBadge>}</td>
            </tr>
            <tr>
              <th scope="row" data-label="Item">Customer signature</th>
              <td data-label="Detail">{evidence.signature_captured ? 'Reference held' : 'No signature held'}</td>
              <td data-label="Status">{evidence.signature_captured ? <StatusBadge tone="ok">Captured</StatusBadge> : <StatusBadge tone="prog">Not yet</StatusBadge>}</td>
            </tr>
            <tr>
              <th scope="row" data-label="Item">Haul-away</th>
              <td data-label="Detail">{evidence.haul_away_status ? 'Old appliance' : 'No status recorded'}</td>
              <td data-label="Status">
                {evidence.haul_away_status === 'collected' && <StatusBadge tone="ok">Old unit collected</StatusBadge>}
                {evidence.haul_away_status && evidence.haul_away_status !== 'collected' && <StatusBadge tone="info">{HAUL_LABEL[evidence.haul_away_status]}</StatusBadge>}
                {!evidence.haul_away_status && <StatusBadge tone="prog">Not yet</StatusBadge>}
              </td>
            </tr>
          </tbody>
        </table>
        <p className="cw-sm">Evidence is complete only when photos, signature and haul-away status are all present.</p>
      </div>
    </div>
  );
}

export function PaymentStatusPanel({ status }: { status: string }) {
  const text =
    status === 'captured'
      ? 'Payment was taken.'
      : status === 'capture_failed' || status === 'declined' || status === 'failed'
        ? 'We could not take the payment. The customer will be contacted.'
        : 'Capture is pending.';
  return (
    <div className="panel">
      <h2 className="panel-head" id="payment-h">Payment status</h2>
      <div className="panel-body">
        <p className="cw-sm">Payment is taken by our system at the event set by configuration. This page only shows the result.</p>
        <p><PaymentBadge status={status} /> {text}</p>
      </div>
    </div>
  );
}

export function AssetPanel({ asset }: { asset: AssetResponse | null }) {
  return (
    <div className="panel">
      <h2 className="panel-head" id="asset-h">Asset record</h2>
      <div className="panel-body">
        {!asset ? (
          <p className="cw-sm">No asset is registered for this order yet. It is registered when the appliance is dispatched.</p>
        ) : (
          <>
            <p><RegistrationBadge status={asset.asset.registration_status} /></p>
            <dl className="cw-rec">
              <div><dt>Serial number</dt><dd>{asset.asset.serial_number}</dd></div>
              <div><dt>Product</dt><dd>{asset.asset.product_sku}</dd></div>
              <div><dt>Registration source</dt><dd>{asset.asset.registration_source}</dd></div>
              <div><dt>Customer reference</dt><dd>{asset.asset.customer_reference}</dd></div>
              <div><dt>Order reference</dt><dd>{asset.asset.order_reference}</dd></div>
            </dl>
            {asset.asset.registration_status === 'registration_failed' && (
              <p className="cw-sm">We could not register the appliance. Our team has been alerted.</p>
            )}
            {asset.asset.registration_status === 'registration_pending' && <p className="cw-sm">We are registering the appliance.</p>}
          </>
        )}
      </div>
    </div>
  );
}

export function UnavailableNotice({ onRetry }: { onRetry: () => void }) {
  return (
    <div className="notice notice-error" role="alert">
      <span className="icon-dot" aria-hidden="true">!</span>
      <div className="flex-1">
        <p className="notice-title">Some details are not available right now</p>
        <p>Home Direct records are unchanged. The other panels on this page are shown. The service reference panel is missing.</p>
        <p className="cw-cap">Reference: SERVICE_MANAGEMENT_UNAVAILABLE</p>
        <button type="button" className="btn btn-primary" onClick={onRetry}>Try again</button>
      </div>
    </div>
  );
}

export function NoAccessNotice({ home }: { home: string }) {
  return (
    <div className="notice notice-error" role="alert">
      <span className="icon-dot" aria-hidden="true">!</span>
      <div className="flex-1">
        <p className="notice-title">You do not have access to this page</p>
        <p>Nothing was changed.</p>
        <Link className="btn btn-primary" to={home}>Go to your home page</Link>
      </div>
    </div>
  );
}

export function CustomerContextNotice({ order }: { order: FulfilmentOrder }) {
  return (
    <div className="notice" role="status">
      <span className="icon-dot" aria-hidden="true">i</span>
      <div className="flex-1">
        <p className="notice-title">Context from the customer</p>
        <p>We will share: order {order.reference}, status shown: {orderStatusLabel(order.status)}. This is the wording the customer saw.</p>
      </div>
    </div>
  );
}
