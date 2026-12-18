import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { orderStatusLabel, PaymentBadge } from '../components/crew/StatusBadge';
import { Notice } from '../components/ui/Notice';
import { listOrders } from '../lib/api/fulfilment';
import { useConfig } from '../lib/config-context';
import { formatDateTime } from '../lib/format';
import type { OrderSummary } from '../types';
import '../components/crew/crew.css';

/** Design-missing screen: built from the crew shell and the care list table pattern. */
export default function CrewJobListPage() {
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
      <h1>Your jobs</h1>
      <p>Choose a job to open its job sheet. One action at a time.</p>
      {failed && <Notice variant="error" title="Your jobs could not be loaded"><p>Nothing was changed. Reload the page to try again.</p></Notice>}
      {!failed && orders === null && <p role="status">Loading your jobs…</p>}
      {orders && orders.length === 0 && <Notice title="No jobs right now"><p>New jobs appear here when a job sheet is issued.</p></Notice>}
      {orders && orders.length > 0 && (
        <table className="cw-table stack">
          <caption>Jobs</caption>
          <thead>
            <tr><th scope="col">Job reference</th><th scope="col">Status</th><th scope="col">Payment</th><th scope="col">Created</th><th scope="col"><span className="vh">Action</span></th></tr>
          </thead>
          <tbody>
            {orders.map((o) => (
              <tr key={o.id}>
                <th scope="row" data-label="Job reference">{o.reference}</th>
                <td data-label="Status">{orderStatusLabel(o.status)}</td>
                <td data-label="Payment"><PaymentBadge status={o.payment_status} /></td>
                <td data-label="Created">{formatDateTime(o.created_at, locale)}</td>
                <td data-label="Action"><Link className="btn btn-primary" to={`/crew/jobs/${o.id}`} aria-label={`Open job ${o.reference}`}>Open job</Link></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
