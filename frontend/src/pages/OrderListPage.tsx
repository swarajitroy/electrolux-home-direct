import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Chip } from '../components/order/Chip';
import { listOrders } from '../lib/api/fulfilment';
import { useConfig } from '../lib/config-context';
import { formatDateTime, formatMoney } from '../lib/format';
import { ROUTES } from '../routes';
import type { OrderSummary } from '../types';
import '../components/order/order.css';

/** Conservative order list (no wireframe): reference, status and total as the server returns them. */
export default function OrderListPage() {
  const { config } = useConfig();
  const locale = config?.locale ?? 'en';
  const [orders, setOrders] = useState<OrderSummary[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    listOrders()
      .then((r) => active && setOrders(r.items))
      .catch(() => active && setFailed(true));
    return () => {
      active = false;
    };
  }, []);

  return (
    <section aria-labelledby="orders-h">
      <h1 id="orders-h">Your orders</h1>
      {failed && <p role="alert">We could not load your orders. Try again later.</p>}
      {!failed && orders === null && <p role="status">Loading your orders…</p>}
      {orders && orders.length === 0 && <p>You have no orders yet. <Link to={ROUTES.home}>Find an appliance</Link></p>}
      {orders && orders.length > 0 && (
        <table className="od-table">
          <caption className="vh">Your orders</caption>
          <thead>
            <tr><th scope="col">Order</th><th scope="col">Placed</th><th scope="col">Status</th><th scope="col">Payment</th><th scope="col">Total</th></tr>
          </thead>
          <tbody>
            {orders.map((o) => (
              <tr key={o.id}>
                <th scope="row"><Link to={ROUTES.order.replace(':orderId', o.id)}>{o.reference}</Link></th>
                <td>{formatDateTime(o.created_at, locale)}</td>
                <td><Chip tone={o.status === 'delivered' ? 'ok' : 'prog'}>{o.status.replace(/_/g, ' ')}</Chip></td>
                <td>{o.payment_status.replace(/_/g, ' ')}</td>
                <td>{formatMoney(o.total_minor, o.currency, locale)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
