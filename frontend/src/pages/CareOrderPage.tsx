import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { AssetPanel, CustomerContextNotice, EvidenceStatusPanel, NoAccessNotice, OrderSummaryCare, PaymentStatusPanel, UnavailableNotice } from '../components/care/CarePanels';
import { JobSheetPanel } from '../components/crew/JobSheetPanel';
import { ReportProblemForm } from '../components/crew/ReportProblemForm';
import { orderStatusLabel } from '../components/crew/StatusBadge';
import { Notice } from '../components/ui/Notice';
import { ApiError } from '../lib/api-client';
import { getOrderAsset } from '../lib/api/assets';
import { getEvidenceStatus, getJobSheet, getOrder } from '../lib/api/fulfilment';
import { useAuth } from '../lib/auth-context';
import { useConfig } from '../lib/config-context';
import { homeForRole } from '../routes';
import type { AssetResponse, EvidenceStatus, FulfilmentOrder, JobSheet } from '../types';
import '../components/crew/crew.css';

interface Data {
  order: FulfilmentOrder;
  sheet: JobSheet | null;
  evidence: EvidenceStatus | null;
  asset: AssetResponse | null;
}

type Load = { state: 'loading' } | { state: 'denied' } | { state: 'missing' } | { state: 'error' } | { state: 'ready'; data: Data };

async function optional<T>(p: Promise<T>): Promise<T | null> {
  try {
    return await p;
  } catch (err) {
    if (err instanceof ApiError && err.status === 403) throw err;
    return null;
  }
}

export default function CareOrderPage() {
  const { orderId = '' } = useParams();
  const { config } = useConfig();
  const { user } = useAuth();
  const locale = config?.locale ?? 'en';
  const home = homeForRole(user?.role ?? 'care');
  const [load, setLoad] = useState<Load>({ state: 'loading' });

  const refresh = useCallback(async () => {
    try {
      const order = await getOrder(orderId);
      const [sheet, evidence, asset] = await Promise.all([
        optional(getJobSheet(orderId)),
        optional(getEvidenceStatus(orderId)),
        optional(getOrderAsset(orderId)),
      ]);
      setLoad({ state: 'ready', data: { order, sheet, evidence, asset } });
    } catch (err) {
      if (err instanceof ApiError && err.status === 403) setLoad({ state: 'denied' });
      else if (err instanceof ApiError && err.status === 404) setLoad({ state: 'missing' });
      else setLoad({ state: 'error' });
    }
  }, [orderId]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  if (load.state === 'loading') return <p role="status">Loading the order record…</p>;
  if (load.state === 'denied') return <NoAccessNotice home={home} />;
  if (load.state === 'missing' || load.state === 'error') {
    return (
      <div>
        <h1>Order record</h1>
        <Notice variant="error" title={load.state === 'missing' ? 'Order not found' : 'The order could not be loaded'}>
          <p>Nothing was changed.</p>
          <Link className="btn btn-primary" to={home}>Back to orders</Link>
        </Notice>
      </div>
    );
  }

  const { order, sheet, evidence, asset } = load.data;
  const cases = order.damage_cases ?? [];
  const latestCase = cases.length > 0 ? cases[cases.length - 1] : null;

  return (
    <div>
      <nav className="cw-crumb" aria-label="Breadcrumb">
        <ol>
          <li><Link to={home}>Care</Link></li>
          <li aria-current="page">Order {order.reference}</li>
        </ol>
      </nav>
      <nav className="stepper" aria-label="Record sections">
        <ul className="steps">
          <li><a href="#order-h" aria-current="true">Order</a></li>
          <li><a href="#delivery-h">Delivery</a></li>
          <li><a href="#payment-h">Payment</a></li>
          <li><a href="#asset-h">Asset</a></li>
          <li id="damage-case">
            {latestCase ? (
              <Link to={`/care/cases/${latestCase.id}`}>Damage case</Link>
            ) : (
              <span className="cw-link-disabled" aria-disabled="true">Damage case: none for this order</span>
            )}
          </li>
        </ul>
      </nav>

      <h1>Order {order.reference}</h1>
      <p>Read-only record. You can see what the customer saw. You cannot change an amount or start a remedy from this page.</p>

      <CustomerContextNotice order={order} />
      <section aria-labelledby="order-h" className="cw-section"><OrderSummaryCare order={order} locale={locale} /></section>
      <section aria-labelledby="delivery-h" className="cw-section">
        {sheet ? <JobSheetPanel sheet={sheet} locale={locale} variant="care" /> : (
          <div className="panel"><h2 className="panel-head" id="delivery-h">Job sheet (read-only)</h2><div className="panel-body"><p className="cw-sm">The job sheet has not been issued yet.</p></div></div>
        )}
        {evidence && <EvidenceStatusPanel evidence={evidence} />}
      </section>
      <section aria-labelledby="payment-h" className="cw-section"><PaymentStatusPanel status={order.payment_status} /></section>
      <section aria-labelledby="asset-h" className="cw-section">
        {asset?.service_reference.status === 'unavailable' && <UnavailableNotice onRetry={() => void refresh()} />}
        <AssetPanel asset={asset} />
      </section>

      <ReportProblemForm kind="care" reference={order.reference} status={orderStatusLabel(order.status)} />
    </div>
  );
}
