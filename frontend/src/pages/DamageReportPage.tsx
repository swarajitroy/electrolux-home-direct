import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { DamageReportForm } from '../components/damage/DamageReportForm';
import { DecisionPanel } from '../components/damage/DecisionPanel';
import { DecisionProblem, useDecision } from '../components/damage/DecisionStates';
import { ReportReceivedPanel } from '../components/damage/ReportReceivedPanel';
import { Chip } from '../components/order/Chip';
import { ApiError } from '../lib/api-client';
import { getOrder } from '../lib/api/fulfilment';
import { useAuth } from '../lib/auth-context';
import { useConfig } from '../lib/config-context';
import { ROUTES } from '../routes';
import type { DamageCase, FulfilmentOrder } from '../types';
import '../components/order/order.css';

type Load = { state: 'loading' } | { state: 'denied' } | { state: 'error' } | { state: 'ready'; order: FulfilmentOrder };

export default function DamageReportPage() {
  const { orderId = '' } = useParams();
  const { config } = useConfig();
  const { user } = useAuth();
  const locale = config?.locale ?? 'en';
  const isCare = user?.role === 'care' || user?.role === 'admin';
  const [load, setLoad] = useState<Load>({ state: 'loading' });
  const [created, setCreated] = useState<DamageCase | null>(null);
  const { decision, request } = useDecision(created?.id ?? null, isCare ? 'care' : 'web');

  useEffect(() => {
    let active = true;
    getOrder(orderId)
      .then((order) => active && setLoad({ state: 'ready', order }))
      .catch((err: unknown) => {
        if (!active) return;
        setLoad(err instanceof ApiError && (err.status === 403 || err.status === 404) ? { state: 'denied' } : { state: 'error' });
      });
    return () => {
      active = false;
    };
  }, [orderId]);

  const orderPath = ROUTES.order.replace(':orderId', orderId);
  if (load.state === 'loading') return <p role="status">Loading your order…</p>;
  if (load.state !== 'ready') {
    return (
      <section>
        <h1>We could not open this order</h1>
        <p role="alert">{load.state === 'denied' ? 'This order is not available to you.' : 'Something went wrong. Please try again.'}</p>
        <Link to={ROUTES.orders}>Back to your orders</Link>
      </section>
    );
  }

  const { order } = load;
  const delivered = order.status === 'delivered';
  const line = order.item ?? order.items?.[0] ?? null;
  const itemName = line ? line.sku : 'Delivered item';

  return (
    <>
      <nav className="crumb" aria-label="Breadcrumb">
        <ol>
          <li><Link to={orderPath}>Your order</Link></li>
          <li aria-current="page">Report damage</li>
        </ol>
      </nav>
      <h1>Report damage to a delivered item</h1>
      <p>Tell us what is wrong and add at least one photo. We will check your report and show you the decision and the rule we used. This page gives a decision only. Nothing is arranged or confirmed from it.</p>

      <div className="od-grid2">
        <div>
          {!delivered && (
            <div className="notice" role="status">
              <span className="icon-dot" aria-hidden="true">i</span>
              <div className="flex-1"><p className="notice-title">Only a delivered item can be reported.</p><p>This order has not been delivered yet. <Link to={orderPath}>Back to your order</Link></p></div>
            </div>
          )}
          {delivered && line && (
            <DamageReportForm orderLineId={line.order_line_id} itemName={itemName} orderReference={order.reference} isCare={isCare} onSubmitted={setCreated} />
          )}
          {created && (
            <ReportReceivedPanel
              damageCase={created}
              locale={locale}
              decisionHref={isCare ? ROUTES.careCase.replace(':caseId', created.id) : '#decision-h'}
            />
          )}
          <div className="od-actions"><Link className="btn" to={orderPath}>Back to your order</Link></div>
        </div>
        <aside className="sh-summary" aria-labelledby="side-h">
          <h2 id="side-h">Your order</h2>
          <div className="sb">
            <div className="sh-row"><span>Order</span><span className="amt">{order.reference}</span></div>
            <div className="sh-row"><span>Status</span><span className="amt">{delivered ? <Chip tone="ok">Delivered</Chip> : <Chip tone="prog">{order.status.replace(/_/g, ' ')}</Chip>}</span></div>
            <div className="sh-row"><span>Report</span><span className="amt">{created ? created.reference : 'Not sent yet'}</span></div>
            <p className="sh-cap">Only a delivered item can be reported.</p>
          </div>
        </aside>
      </div>

      {created && (
        <section aria-labelledby="decision-h">
          <h2 id="decision-h" tabIndex={-1}>Decision on your report</h2>
          {decision.state === 'idle' && (
            <button type="button" className="btn btn-primary" onClick={() => void request()}>See the decision</button>
          )}
          {decision.state === 'ready' && (
            <>
              <p role="status" className="sh-sm">Decision ready.</p>
              <DecisionPanel decision={decision.decision} locale={locale} viewCaseHref={isCare ? ROUTES.careCase.replace(':caseId', created.id) : '#received'} itemName={created.item_name} />
            </>
          )}
          <DecisionProblem state={decision} staff={isCare} onRetry={() => void request()} editHref="#form-h" />
        </section>
      )}
    </>
  );
}
