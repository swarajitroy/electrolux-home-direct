import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { AfterDeliveryPanel } from '../components/order/AfterDeliveryPanel';
import { Chip } from '../components/order/Chip';
import { MessagesPanel } from '../components/order/MessagesPanel';
import { OrderTimeline } from '../components/order/OrderTimeline';
import { PaymentStatusPanel } from '../components/order/PaymentStatusPanel';
import { StepIndicator } from '../components/ui/StepIndicator';
import { ApiError } from '../lib/api-client';
import { getOrder } from '../lib/api/fulfilment';
import { getOrderStatus } from '../lib/api/status';
import { useConfig } from '../lib/config-context';
import { formatWindow } from '../lib/format';
import { ROUTES } from '../routes';
import type { FulfilmentOrder, OrderStatus } from '../types';
import '../components/order/order.css';

type Load =
  | { state: 'loading' }
  | { state: 'denied' }
  | { state: 'missing' }
  | { state: 'error' }
  | { state: 'ready'; order: FulfilmentOrder; status: OrderStatus };

function servicesText(services: Record<string, boolean>): string {
  const parts: string[] = [];
  if (services.installation) parts.push('Installation');
  if (services.haul_away) parts.push('haul-away of your old appliance');
  if (parts.length === 0) return 'Delivery only';
  const text = parts.join(', ');
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export default function OrderConfirmationPage() {
  const { orderId = '' } = useParams();
  const { config } = useConfig();
  const locale = config?.locale ?? 'en';
  const [load, setLoad] = useState<Load>({ state: 'loading' });
  const [copied, setCopied] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const [order, status] = await Promise.all([getOrder(orderId), getOrderStatus(orderId)]);
      setLoad({ state: 'ready', order, status });
    } catch (err) {
      if (err instanceof ApiError && err.status === 403) setLoad({ state: 'denied' });
      else if (err instanceof ApiError && err.status === 404) setLoad({ state: 'missing' });
      else setLoad({ state: 'error' });
    }
  }, [orderId]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  if (load.state === 'loading') return <p role="status">Loading your order…</p>;
  if (load.state === 'denied') {
    return (
      <section>
        <h1>You cannot view this order</h1>
        <p>This order belongs to another account. <Link to={ROUTES.orders}>Back to your orders</Link></p>
      </section>
    );
  }
  if (load.state === 'missing') {
    return (
      <section>
        <h1>We could not find this order</h1>
        <p><Link to={ROUTES.orders}>Back to your orders</Link></p>
      </section>
    );
  }
  if (load.state === 'error') {
    return (
      <section>
        <h1>We could not load your order</h1>
        <p role="alert">Something went wrong. Nothing has changed on your order.</p>
        <button type="button" className="btn btn-primary" onClick={() => { setLoad({ state: 'loading' }); void refresh(); }}>Check again</button>
      </section>
    );
  }

  const { order, status } = load;
  const booking = order.booking;
  const windowText = booking ? formatWindow(booking.starts_at, booking.ends_at, locale) : '';
  const notBooked = booking?.status === 'failed';
  const confirming = !notBooked && booking?.status !== 'committed' && status.order_status === 'created';
  const booked = !notBooked && !confirming;
  const reportPath = ROUTES.reportDamage.replace(':orderId', order.id);

  const copyRef = async () => {
    try {
      await navigator.clipboard.writeText(order.reference);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  };

  return (
    <>
      <nav className="crumb" aria-label="Breadcrumb">
        <ol>
          <li><Link to={ROUTES.home}>Home</Link></li>
          <li aria-current="page">Your order</li>
        </ol>
      </nav>
      <StepIndicator current={5} />

      <section aria-labelledby="conf-h">
        <h1 id="conf-h">Your order is placed</h1>
        <p role="status" className="sh-sm">{booked ? 'Order placed. Delivery window booked.' : 'Order placed.'}</p>
        <div className="notice notice-success">
          <span className="icon-dot" aria-hidden="true">{'\u2713'}</span>
          <div className="flex-1">
            <p className="notice-title">Order <span className="sh-ref">{order.reference}</span></p>
            <p>
              Keep this reference. It does not change.{' '}
              <button type="button" className="od-linkbtn" onClick={() => void copyRef()}>Copy order reference</button>
              {copied && <span role="status"> Copied.</span>}
            </p>
            <p>
              <Chip tone="ok">Order placed</Chip>
              {booked && <Chip tone="ok">Booked</Chip>}
              {order.payment_status === 'authorized' && <Chip tone="prog">Payment approved</Chip>}
            </p>
          </div>
        </div>
        <dl className="od-rec">
          <div><dt>Delivery window</dt><dd>{windowText || 'Not confirmed yet'}</dd></div>
          <div><dt>Services</dt><dd>{servicesText(order.services)}</dd></div>
          <div>
            <dt>Payment</dt>
            <dd>{status.payment_label === 'Paid' ? 'Your payment was taken.' : status.payment_label === 'Payment problem' ? 'We could not take the payment. We will contact you.' : 'Your card was approved. The money has not been taken yet.'}</dd>
          </div>
        </dl>
        <h2 className="h3">What happens next</h2>
        <ol>
          <li>The delivery crew receives the details for your job.</li>
          <li>We send you a reminder and, on the day, an update on your arrival time.</li>
          <li>The crew delivers, installs and collects your old appliance.</li>
        </ol>
        <div className="od-actions">
          <a className="btn btn-primary" href="#timeline-h">View order status</a>
          <a className="btn" href="#help">Contact support</a>
        </div>
      </section>

      {confirming && (
        <div className="notice notice-pending" role="status">
          <span className="icon-dot" aria-hidden="true">!</span>
          <div className="flex-1">
            <p className="notice-title"><Chip tone="attn">Checking</Chip> Your order is placed. We are confirming your delivery window.</p>
            <p>Your window is not confirmed yet. We are still checking this and nothing has been confirmed. <Chip tone="prog">Window held</Chip></p>
            <div className="od-actions">
              <button type="button" className="btn btn-primary" onClick={() => void refresh()}>Check again</button>
              <a className="btn" href="#help">Contact support</a>
            </div>
          </div>
        </div>
      )}
      {notBooked && (
        <div className="notice notice-error" role="alert">
          <span className="icon-dot" aria-hidden="true">!</span>
          <div className="flex-1">
            <p className="notice-title"><Chip tone="prob">Not booked</Chip> We could not book this window</p>
            <p>We could not book this window. Nothing has been booked. No delivery is promised until you have a booked window.</p>
            <div className="od-actions">
              <Link className="btn btn-primary" to={ROUTES.deliveryWindow}>Choose another window</Link>
              <a className="btn" href="#help">Contact support</a>
            </div>
          </div>
        </div>
      )}

      <OrderTimeline orderStatus={status.order_status} timeline={order.timeline ?? []} deliveredAt={status.delivered_at} locale={locale} />
      <PaymentStatusPanel label={status.payment_label} />
      {status.needs_attention && (
        <div className="notice" role="status">
          <span className="icon-dot" aria-hidden="true">i</span>
          <div className="flex-1">
            <p className="notice-title"><Chip tone="attn">Needs attention</Chip> If delivery cannot be completed</p>
            <p>There was a problem completing your delivery. We will contact you with the next step.</p>
            <a className="btn" href="#help">Contact support</a>
          </div>
        </div>
      )}
      <MessagesPanel messages={status.messages} />
      <AfterDeliveryPanel status={status} reportPath={reportPath} locale={locale} />
    </>
  );
}
