import { useCallback, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { PaymentFrame } from '../components/shopper/PaymentFrame';
import { PaymentStateNotice, type PaymentState } from '../components/shopper/PaymentStateNotice';
import { OrderSummaryPanel } from '../components/shopper/OrderSummaryPanel';
import { PaymentKeys } from '../components/shopper/paymentKeys';
import { Button } from '../components/ui/Button';
import { HelpBand } from '../components/ui/HelpBand';
import { Notice } from '../components/ui/Notice';
import { StepIndicator } from '../components/ui/StepIndicator';
import { ApiError, sandboxUrl } from '../lib/api-client';
import { createQuote } from '../lib/api/checkout';
import { createOrder, reserveCapacity } from '../lib/api/orders';
import { authorizePayment } from '../lib/api/payments';
import { useConfig } from '../lib/config-context';
import { formatDateTime, formatWindow } from '../lib/format';
import { resetShopping, updateShopping, useShopping } from '../lib/shopping-state';
import { ROUTES } from '../routes';
import '../components/shopper/shopper.css';

const FIT_TEXT = { fits: 'It should fit, based on your measurements', fits_with_kit: 'It should fit with an install kit', does_not_fit: 'It may not fit this space' } as const;

function stateFor(err: unknown): PaymentState {
  if (err instanceof ApiError) {
    if (err.status === 0) return { kind: 'offline' };
    switch (err.detail) {
      case 'PAYMENT_AUTHORIZATION_FAILED': return { kind: 'declined' };
      case 'CAPACITY_UNAVAILABLE': return { kind: 'window_gone' };
      case 'PARTNER_TIMEOUT': return { kind: 'pending' };
      case 'IDEMPOTENCY_KEY_REUSED': return { kind: 'replay' };
      case 'CONFLICT':
      case 'VALIDATION_ERROR':
      case 'NOT_FOUND': return { kind: 'price_expired' };
      default: return { kind: 'error' };
    }
  }
  return { kind: 'error' };
}

export default function CheckoutPage() {
  const shop = useShopping();
  const { config } = useConfig();
  const navigate = useNavigate();
  const locale = config?.locale ?? 'en';
  const keys = useRef(new PaymentKeys());
  const token = useRef<string | null>(null);
  const paymentId = useRef<string | null>(null);
  const orderId = useRef<string | null>(null);
  const busyRef = useRef(false);
  const [busy, setBusy] = useState(false);
  const [state, setState] = useState<PaymentState | null>(null);
  const [cardReady, setCardReady] = useState(false);
  const [frameKey, setFrameKey] = useState(0);

  const onToken = useCallback((t: string) => {
    token.current = t;
    setCardReady(true);
    setState((s) => (s?.kind === 'no_card' ? null : s));
  }, []);

  const quote = shop.quote;
  const product = shop.product;
  const chosen = shop.window;

  if (!quote || !product || !chosen) {
    return (
      <div>
        <StepIndicator current={4} />
        <h1>Review and pay</h1>
        <Notice title="Review your order first">
          <p>There is no order to pay for yet. Add your services on the previous step and review your order.</p>
          <div className="actions"><Button variant="primary" to={ROUTES.fitCheck}>Back to add-ons</Button></div>
        </Notice>
      </div>
    );
  }

  const windowText = formatWindow(chosen.starts_at, chosen.ends_at, locale);
  const heldUntil = formatDateTime(quote.held_until, locale);
  const servicesText = ['Delivery', quote.services.installation ? 'installation' : '', quote.services.haul_away ? 'haul-away of your old appliance' : ''].filter(Boolean).join(', ');

  async function pay() {
    if (busyRef.current || !quote) return;
    if (!navigator.onLine) {
      setState({ kind: 'offline' });
      return;
    }
    if (!paymentId.current && !token.current) {
      setState({ kind: 'no_card' });
      return;
    }
    busyRef.current = true;
    setBusy(true);
    setState(null);
    try {
      if (!paymentId.current && token.current) {
        const payment = await authorizePayment(
          { checkout_quote_id: quote.id, payment_token: token.current, amount_minor: quote.amounts.total_minor, currency: quote.amounts.currency },
          keys.current.get('authorize'),
        );
        paymentId.current = payment.id;
      }
      if (!orderId.current && paymentId.current) {
        const order = await createOrder({ checkout_quote_id: quote.id, payment_id: paymentId.current }, keys.current.get('order'));
        orderId.current = order.id;
      }
      if (orderId.current) {
        await reserveCapacity(orderId.current, keys.current.get('reserve'));
        const id = orderId.current;
        resetShopping();
        navigate(ROUTES.order.replace(':orderId', id));
      }
    } catch (err) {
      const next = stateFor(err);
      if (next.kind === 'declined') {
        token.current = null;
        setCardReady(false);
        keys.current.rotate('authorize');
      }
      setState(next);
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  }

  function tryAnotherCard() {
    token.current = null;
    paymentId.current = null;
    setCardReady(false);
    keys.current.rotate('authorize');
    setFrameKey((k) => k + 1);
    setState(null);
  }

  async function updatePrice() {
    if (!quote || !product || !chosen) return;
    try {
      const fresh = await createQuote({
        postcode: shop.postcode.trim(),
        sku: product.sku,
        window_id: chosen.id,
        services: quote.services,
        fit_check_id: shop.fit?.id ?? null,
      });
      paymentId.current = null;
      orderId.current = null;
      token.current = null;
      setCardReady(false);
      keys.current.rotate();
      setFrameKey((k) => k + 1);
      updateShopping({ quote: fresh, quotedAt: new Date().toISOString() });
      setState(null);
    } catch (err) {
      setState(err instanceof ApiError && err.detail === 'CAPACITY_UNAVAILABLE' ? { kind: 'window_gone' } : stateFor(err));
    }
  }

  function showEarlier() {
    navigate(orderId.current ? ROUTES.order.replace(':orderId', orderId.current) : ROUTES.orders);
  }

  const wording = config?.capture_event.wording;

  return (
    <div>
      <nav className="crumb" aria-label="Breadcrumb">
        <ol className="m-0 flex list-none gap-2 p-0">
          <li><Link to={ROUTES.home}>Find an appliance</Link></li>
          <li><Link to={ROUTES.fitCheck}>/ Fit and add-ons</Link></li>
          <li aria-current="page">/ Review and pay</li>
        </ol>
      </nav>
      <StepIndicator current={4} />
      <h1>Review and pay</h1>
      <p>Check everything below. Nothing is paid or booked until you select Pay and place order.</p>

      <div className="sh-grid2">
        <div>
          <section aria-labelledby="det-h">
            <h2 id="det-h" className="h3">Your delivery</h2>
            <dl className="sh-rec">
              <div><dt>Appliance</dt><dd>{product.name}, model reference: {product.model_reference}</dd></div>
              <div><dt>Delivery window</dt><dd>{windowText}</dd></div>
              <div><dt>Services</dt><dd>{servicesText}</dd></div>
              <div><dt>Fit check</dt><dd>{shop.fit ? FIT_TEXT[shop.fit.result] : 'Not checked'}</dd></div>
            </dl>
            <div className="notice" role="status">
              <span className="icon-dot" aria-hidden="true">i</span>
              <div className="flex-1">
                <p className="notice-title"><span className="sh-chip">Window held</span> Your window is held for you</p>
                <p>We are holding {windowText} for you until {heldUntil}. It is not booked yet. If it is released you can choose another window and nothing is charged.</p>
              </div>
            </div>
          </section>

          <section aria-labelledby="pay-h">
            <h2 id="pay-h" className="h3">Payment</h2>
            <form onSubmit={(e) => { e.preventDefault(); void pay(); }}>
              <PaymentFrame onToken={onToken} frameKey={frameKey} />
              {cardReady && <p role="status" className="sh-sm">Card details received by the payment provider.</p>}
              <p className="sh-sm">
                Payment terms: wording supplied by configuration for the launch market.{' '}
                <a href={sandboxUrl('/psp/terms')} target="_blank" rel="noreferrer">Read the payment terms</a>
              </p>
              {state && (
                <PaymentStateNotice
                  state={state}
                  heldUntil={heldUntil}
                  onTryAnotherCard={tryAnotherCard}
                  onUpdatePrice={() => void updatePrice()}
                  onCheckAgain={() => void pay()}
                  onShowEarlier={showEarlier}
                  onTryAgain={() => void pay()}
                />
              )}
              <div className="actions">
                <Button type="submit" variant="primary" aria-busy={busy} disabled={busy}>{busy ? 'Working' : 'Pay and place order'}</Button>
                <Button to={`${ROUTES.fitCheck}#addons`}>Back to add-ons</Button>
              </div>
              {busy && <p role="status" className="sh-sm">Placing your order. Further presses are ignored while we wait for the payment provider.</p>}
              <p className="sh-sm">Your card will be approved now. We take the payment as stated in the order summary, at the event our system names.</p>
              {wording && <p className="sh-xs">{wording}</p>}
            </form>
          </section>
        </div>

        <OrderSummaryPanel
          quote={quote}
          applianceName={product.name}
          modelReference={product.model_reference}
          windowText={windowText}
          confirmedAt={shop.quotedAt}
          locale={locale}
        />
      </div>
      <HelpBand shares="step: Pay, status shown on this page, selected window and any message displayed" />
    </div>
  );
}
