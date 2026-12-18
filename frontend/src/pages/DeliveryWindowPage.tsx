import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { SelectionSummary } from '../components/shopper/SelectionSummary';
import { ServiceOptions } from '../components/shopper/ServiceOptions';
import { SignInDialog } from '../components/shopper/SignInDialog';
import { useSlow } from '../components/shopper/useSlow';
import { WindowPicker } from '../components/shopper/WindowPicker';
import { Button } from '../components/ui/Button';
import { Notice } from '../components/ui/Notice';
import { StepIndicator } from '../components/ui/StepIndicator';
import { useAuth } from '../lib/auth-context';
import { queryWindows } from '../lib/api/capacity';
import { useConfig } from '../lib/config-context';
import { formatDateTime, formatWindow } from '../lib/format';
import { getShopping, updateShopping, useShopping } from '../lib/shopping-state';
import { ROUTES } from '../routes';
import type { CapacityWindow, ServiceCode } from '../types';
import '../components/shopper/shopper.css';

type Phase = 'loading' | 'ready' | 'empty' | 'timeout';

const SERVICE_LABEL: Record<ServiceCode, string> = { delivery: 'delivery', installation: 'installation', haul_away: 'haul-away' };

export default function DeliveryWindowPage() {
  const shop = useShopping();
  const { config } = useConfig();
  const { user } = useAuth();
  const navigate = useNavigate();
  const requestId = useRef(0);
  const goneRef = useRef<HTMLParagraphElement>(null);
  const [phase, setPhase] = useState<Phase>('loading');
  const [windows, setWindows] = useState<CapacityWindow[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [confirmedAt, setConfirmedAt] = useState<string | null>(null);
  const [stale, setStale] = useState(false);
  const [gone, setGone] = useState(false);
  const [dialog, setDialog] = useState(false);
  const slow = useSlow(phase === 'loading');
  const locale = config?.locale ?? 'en';
  const product = shop.product;

  const load = useCallback(async (): Promise<CapacityWindow[] | null> => {
    const s = getShopping();
    if (!s.product || !s.postcode.trim()) return null;
    const id = ++requestId.current;
    setPhase((p) => (p === 'ready' ? p : 'loading'));
    try {
      const res = await queryWindows({
        postcode: s.postcode.trim(),
        size_class: s.product.size_class,
        services: ['delivery', ...s.services],
      });
      if (id !== requestId.current) return null;
      setWindows(res.windows);
      setMessage(res.message);
      setConfirmedAt(new Date().toISOString());
      setStale(false);
      setPhase(res.windows.length === 0 ? 'empty' : 'ready');
      return res.windows;
    } catch {
      if (id !== requestId.current) return null;
      setStale(true);
      setPhase((p) => (p === 'ready' ? p : 'timeout'));
      return null;
    }
  }, []);

  useEffect(() => {
    void load();
    return () => {
      requestId.current += 1;
    };
  }, [load]);

  useEffect(() => {
    if (gone) goneRef.current?.focus();
  }, [gone]);

  if (!product || !shop.postcode.trim()) {
    return (
      <div>
        <StepIndicator current={2} />
        <h1>Choose a delivery window</h1>
        <Notice title="Choose an appliance first">
          <p>Enter your postcode and choose an appliance so we can show the windows that apply.</p>
          <div className="actions"><Button variant="primary" to={ROUTES.home}>Back to appliances</Button></div>
        </Notice>
      </div>
    );
  }

  async function updateWindows() {
    setGone(false);
    const fresh = await load();
    const chosenNow = getShopping().window;
    if (fresh && chosenNow && !fresh.some((w) => w.id === chosenNow.id)) {
      updateShopping({ window: null });
      setGone(true);
    }
  }

  async function onContinue() {
    const chosenNow = getShopping().window;
    if (!chosenNow) return;
    if (!user) {
      setDialog(true);
      return;
    }
    const fresh = await load();
    if (fresh === null) return;
    if (!fresh.some((w) => w.id === chosenNow.id)) {
      updateShopping({ window: null });
      setGone(true);
      return;
    }
    navigate(ROUTES.fitCheck);
  }

  const chosen = shop.window;
  const names = ['delivery', ...shop.services].map((s) => SERVICE_LABEL[s as ServiceCode]);
  const includes = shop.services.length > 0 ? `Includes ${names.slice(1).join(' and ')}.` : 'Delivery only.';
  const servicesText = names.join(', ').replace(/^./, (c) => c.toUpperCase());

  return (
    <div>
      <nav className="crumb" aria-label="Breadcrumb">
        <ol className="m-0 flex list-none gap-2 p-0">
          <li><Link to={ROUTES.home}>Find an appliance</Link></li>
          <li aria-current="page">/ Delivery window</li>
        </ol>
      </nav>
      <StepIndicator current={2} />
      <h1>Choose a delivery window</h1>
      <p>Windows are two hours long and come from real delivery capacity. Nothing is booked until you place your order.</p>

      <div className="sh-grid2">
        <div>
          <ServiceOptions
            selected={shop.services}
            busy={phase === 'loading'}
            onChange={(services) => updateShopping({ services })}
            onUpdate={() => void updateWindows()}
          />

          <section id="windows" aria-labelledby="win-h">
            <h2 id="win-h" className="h3">Available windows for postcode: {shop.postcode.trim()}</h2>

            {phase === 'loading' && (
              <div role="status">
                {!slow && <p className="sh-sm">Checking delivery windows.</p>}
                <div className="sh-skel" aria-hidden="true" />
                <div className="sh-skel" aria-hidden="true" />
                {slow && (
                  <>
                    <p className="sh-sm">This is taking longer than usual.</p>
                    <Button onClick={() => void load()}>Try again</Button>
                  </>
                )}
              </div>
            )}

            {phase === 'timeout' && (
              <Notice variant="pending" title="We are still checking">
                <p>We are still checking this. Nothing has been confirmed yet. No window is shown as available until the system says so.</p>
                <div className="actions">
                  <a className="btn btn-primary" href="#help">Contact support</a>
                  <Button onClick={() => void load()}>Check again</Button>
                </div>
              </Notice>
            )}

            {phase === 'empty' && (
              <Notice title="No delivery windows are available">
                <p>{message ?? 'No delivery windows are available'} for these services at this postcode right now. No substitute date is offered.</p>
                <div className="actions">
                  <a className="btn btn-primary" href="#help">Contact support</a>
                  <a className="btn" href="#svc-h">Change services</a>
                </div>
              </Notice>
            )}

            {gone && (
              <Notice variant="error" title="That window is no longer available">
                <p ref={goneRef} tabIndex={-1}>The window you chose is no longer available. Nothing has been booked. Choose another window. Your postcode and services are kept.</p>
                <div className="actions">
                  <a className="btn btn-primary" href="#windows">Choose another window</a>
                  <a className="btn" href="#help">Contact support</a>
                </div>
              </Notice>
            )}

            {phase === 'ready' && (
              <>
                <p role="status" className="sh-sm">
                  {windows.length} delivery {windows.length === 1 ? 'window' : 'windows'} found for {names.join(', ')}.
                  {confirmedAt && <> Last confirmed {formatDateTime(confirmedAt, locale)}.</>}
                </p>
                {stale && (
                  <div className="sh-sm">
                    <p>The list could not be refreshed. Last confirmed {formatDateTime(confirmedAt, locale)}. The list below may be out of date.</p>
                    <div className="actions"><Button variant="primary" onClick={() => void updateWindows()}>Update</Button></div>
                  </div>
                )}
                <form onSubmit={(e) => { e.preventDefault(); void onContinue(); }}>
                  <WindowPicker
                    windows={windows}
                    chosenId={chosen?.id ?? null}
                    locale={locale}
                    includes={includes}
                    onChoose={(w) => { setGone(false); updateShopping({ window: w }); }}
                  />
                  {chosen && (
                    <p role="status" className="sh-sm">
                      <span className="sh-status attn"><span className="icon-dot" aria-hidden="true">{'\u25D7'}</span>Window selected</span>{' '}
                      Window selected. It is held for you only when you review your order, and we say so there.
                    </p>
                  )}
                  <div className="actions">
                    <Button type="submit" variant="primary" disabled={!chosen}>Continue to fit and add-ons</Button>
                    <Button to={ROUTES.home}>Back to appliances</Button>
                  </div>
                  <p className="sh-xs">Dates and times come only from delivery capacity, never from an estimate.</p>
                </form>
              </>
            )}

            {phase !== 'ready' && (
              <div className="actions"><Button to={ROUTES.home}>Back to appliances</Button></div>
            )}
          </section>
        </div>

        <SelectionSummary
          appliance={product.name}
          postcode={shop.postcode.trim()}
          services={servicesText}
          window={chosen ? formatWindow(chosen.starts_at, chosen.ends_at, locale) : null}
        />
      </div>

      {dialog && <SignInDialog returnTo={ROUTES.deliveryWindow} onClose={() => setDialog(false)} />}
    </div>
  );
}
