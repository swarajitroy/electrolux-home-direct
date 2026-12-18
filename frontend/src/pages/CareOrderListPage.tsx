import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { orderStatusLabel, PaymentBadge } from '../components/crew/StatusBadge';
import { Notice } from '../components/ui/Notice';
import { listOrders } from '../lib/api/fulfilment';
import { useConfig } from '../lib/config-context';
import { formatDateTime, formatMoney } from '../lib/format';
import type { OrderSummary } from '../types';
import '../components/crew/crew.css';

/** Design-missing screen: a read-only list in the care table pattern. */
export default function CareOrderListPage() {
  const { config } = useConfig();
  const locale = config?.locale ?? 'en';
  const [orders, setOrders] = useState<OrderSummary[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    listOrders()
      .then((r) => { if (active) setOrders(r.items); })
      .catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, []);

  return (
    <div>
      <h1>Order record</h1>
      <p>Choose an order to see its read-only record.</p>
      {failed && <Notice variant="error" title="Orders could not be loaded"><p>Nothing was changed. Reload the page to try again.</p></Notice>}
      {!failed && orders === null && <p role="status">Loading orders…</p>}
      {orders && orders.length === 0 && <Notice title="No orders yet"><p>Orders appear here once customers place them.</p></Notice>}
      {orders && orders.length > 0 && (
        <table className="cw-table stack">
          <caption>Orders</caption>
          <thead>
            <tr><th scope="col">Order ID</th><th scope="col">Status</th><th scope="col">Payment</th><th scope="col">Total paid and due</th><th scope="col">Created</th></tr>
          </thead>
          <tbody>
            {orders.map((o) => (
              <tr key={o.id}>
                <th scope="row" data-label="Order ID"><Link to={`/care/orders/${o.id}`}>{o.reference}</Link></th>
                <td data-label="Status">{orderStatusLabel(o.status)}</td>
                <td data-label="Payment"><PaymentBadge status={o.payment_status} /></td>
                <td data-label="Total paid and due">{formatMoney(o.total_minor, o.currency, locale)}</td>
                <td data-label="Created">{formatDateTime(o.created_at, locale)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
