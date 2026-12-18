import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { CaseRecordPanel } from '../components/damage/CaseRecordPanel';
import { DecisionPanel } from '../components/damage/DecisionPanel';
import { DecisionProblem, useDecision } from '../components/damage/DecisionStates';
import { ApiError } from '../lib/api-client';
import { getDamageCase } from '../lib/api/damage';
import { useConfig } from '../lib/config-context';
import { ROUTES } from '../routes';
import type { DamageCase } from '../types';
import '../components/order/order.css';

type Load = { state: 'loading' } | { state: 'missing' } | { state: 'error' } | { state: 'ready'; damageCase: DamageCase };

/**
 * Care view of a damage case. Care sees the same case and decision as the customer, cannot change a fee,
 * an outcome or a rule, and cannot start a remedy from here.
 */
export default function CareCasePage() {
  const { caseId = '' } = useParams();
  const { config } = useConfig();
  const locale = config?.locale ?? 'en';
  const [load, setLoad] = useState<Load>({ state: 'loading' });
  const { decision, request } = useDecision(caseId, 'care');

  useEffect(() => {
    let active = true;
    getDamageCase(caseId)
      .then((damageCase) => active && setLoad({ state: 'ready', damageCase }))
      .catch((err: unknown) => active && setLoad(err instanceof ApiError && (err.status === 404 || err.status === 403) ? { state: 'missing' } : { state: 'error' }));
    return () => {
      active = false;
    };
  }, [caseId]);

  if (load.state === 'loading') return <p role="status">Loading the case…</p>;
  if (load.state !== 'ready') {
    return (
      <section>
        <h1>Case not available</h1>
        <p role="alert">{load.state === 'missing' ? 'We could not find this case.' : 'Something went wrong while loading the case.'}</p>
        <Link to={ROUTES.care}>Back to orders</Link>
      </section>
    );
  }

  const c = load.damageCase;
  const decided = decision.state === 'ready' ? decision.decision : null;

  return (
    <section aria-labelledby="care-h">
      <h1 id="care-h">Case {c.reference}</h1>
      <p className="sh-sm">
        A care agent sees the same case and decision as the customer. The agent can take a report on the customer&apos;s behalf when photos fail. The agent cannot change a fee, an outcome or a rule, and cannot start a remedy from this page.
      </p>
      <div className="notice">
        <span className="icon-dot" aria-hidden="true">i</span>
        <div className="flex-1">
          <p className="notice-title">Context shared by the customer</p>
          <p>We will share: order {c.order_reference}, item {c.item_name}, {c.photo_count} {c.photo_count === 1 ? 'photo' : 'photos'} uploaded, step: Report damage.</p>
        </div>
      </div>

      <CaseRecordPanel damageCase={c} decision={decided} locale={locale} />

      <h2>Decision on the report</h2>
      {decision.state === 'idle' && <button type="button" className="btn btn-primary" onClick={() => void request()}>Check the decision</button>}
      {decided && <DecisionPanel decision={decided} locale={locale} itemName={c.item_name} />}
      <DecisionProblem state={decision} staff onRetry={() => void request()} />
    </section>
  );
}
