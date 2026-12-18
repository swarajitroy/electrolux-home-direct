import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { OfferCard } from '../components/shopper/OfferCard';
import { OfferFilterChips } from '../components/shopper/OfferFilterChips';
import { PostcodeForm, type MeasureField } from '../components/shopper/PostcodeForm';
import { useSlow } from '../components/shopper/useSlow';
import { Button } from '../components/ui/Button';
import { Notice } from '../components/ui/Notice';
import { StepIndicator } from '../components/ui/StepIndicator';
import { ApiError } from '../lib/api-client';
import { checkEligibility } from '../lib/api/catalogue';
import { useConfig } from '../lib/config-context';
import { getShopping, updateShopping, useShopping } from '../lib/shopping-state';
import { ROUTES } from '../routes';
import type { Dimensions, EligibilityResponse, Offer, OfferFilter } from '../types';
import '../components/shopper/shopper.css';

type Phase = 'initial' | 'loading' | 'results' | 'not_covered' | 'failed';

const POSTCODE_ERROR = 'Postcode: enter the postcode where the appliance will be delivered.';

function dimensionsFrom(s: { width: string; height: string; depth: string }): Dimensions | undefined {
  const out: Dimensions = {};
  (['width', 'height', 'depth'] as const).forEach((k) => {
    const n = Number(s[k]);
    if (s[k].trim() !== '' && Number.isFinite(n) && n > 0) out[k] = n;
  });
  return Object.keys(out).length > 0 ? out : undefined;
}

export default function PostcodeOffersPage() {
  const shop = useShopping();
  const { config } = useConfig();
  const navigate = useNavigate();
  const postcodeRef = useRef<HTMLInputElement>(null);
  const requestId = useRef(0);
  const [phase, setPhase] = useState<Phase>('initial');
  const [filter, setFilter] = useState<OfferFilter>('all');
  const [data, setData] = useState<EligibilityResponse | null>(null);
  const [fieldError, setFieldError] = useState<string | null>(null);
  const slow = useSlow(phase === 'loading');
  const locale = config?.locale ?? 'en';

  const run = useCallback(
    async (nextFilter: OfferFilter) => {
      const s = getShopping();
      const postcode = s.postcode.trim();
      if (postcode.length < 3) {
        setPhase('not_covered');
        setFieldError(POSTCODE_ERROR);
        setData(null);
        postcodeRef.current?.focus();
        return;
      }
      if (!config) {
        setPhase('failed');
        return;
      }
      const id = ++requestId.current;
      setFieldError(null);
      setPhase('loading');
      try {
        const res = await checkEligibility({ postcode, market: config.market, dimensions: dimensionsFrom(s), filter: nextFilter });
        if (id !== requestId.current) return;
        setFilter(nextFilter);
        setData(res);
        if (res.filter_counts.all === 0 && res.offers.length === 0) {
          setPhase('not_covered');
          setFieldError(POSTCODE_ERROR);
        } else {
          setPhase('results');
        }
      } catch (err) {
        if (id !== requestId.current) return;
        if (err instanceof ApiError && err.status === 422) {
          setData(null);
          setPhase('not_covered');
          setFieldError(POSTCODE_ERROR);
          postcodeRef.current?.focus();
        } else {
          setPhase('failed');
        }
      }
    },
    [config],
  );

  useEffect(
    () => () => {
      requestId.current += 1;
    },
    [],
  );

  function choose(offer: Offer, to: string) {
    updateShopping({
      product: { sku: offer.sku, name: offer.name, model_reference: offer.model_reference, size_class: offer.size_class },
      window: null,
    });
    navigate(to);
  }

  const counts = data?.filter_counts;
  const hasDims = dimensionsFrom(shop) !== undefined;

  return (
    <div>
      <nav className="crumb" aria-label="Breadcrumb">
        <ol className="m-0 flex list-none gap-2 p-0">
          <li><Link to={ROUTES.home}>Home</Link></li>
          <li aria-current="page">/ Find an appliance</li>
        </ol>
      </nav>
      <StepIndicator current={1} />
      <h1>Find an appliance that fits and can be delivered</h1>
      <p>Enter the postcode where the appliance will be delivered. We show only appliances that can be delivered there, with the earliest real delivery window.</p>

      <section aria-labelledby="lookup-h">
        <h2 id="lookup-h" className="h3">Check delivery and space</h2>
        <PostcodeForm
          postcode={shop.postcode}
          width={shop.width}
          height={shop.height}
          depth={shop.depth}
          busy={phase === 'loading'}
          fieldError={fieldError}
          postcodeRef={postcodeRef}
          onPostcode={(v) => updateShopping({ postcode: v })}
          onMeasure={(f: MeasureField, v) => updateShopping({ [f]: v })}
          onSubmit={() => void run('all')}
        />
        <div role="status" className="sh-sm">
          {phase === 'results' && counts && (
            <p>
              <span className="sh-status ok"><span className="icon-dot" aria-hidden="true">{'\u2713'}</span>Delivery confirmed</span>{' '}
              Delivery to this postcode confirmed. {hasDims ? `${counts.fits_space} appliances match your space.` : `${counts.all} appliances match.`}
            </p>
          )}
          {phase === 'loading' && !slow && <p>Checking delivery for the postcode you entered.</p>}
        </div>
      </section>

      {phase === 'loading' && (
        <section aria-label="Loading appliances">
          <div className="sh-skel" aria-hidden="true" />
          <div className="sh-skel" aria-hidden="true" />
          {slow && (
            <div role="status">
              <p className="sh-sm">This is taking longer than usual.</p>
              <Button onClick={() => void run(filter)}>Try again</Button>
            </div>
          )}
        </section>
      )}

      {phase === 'not_covered' && (
        <Notice title="We could not confirm delivery to this postcode">
          <p>No service is promised for this postcode. Check the postcode, or contact support and we will look at it with you.</p>
          <div className="actions">
            <a className="btn btn-primary" href="#help">Contact support</a>
            <Button onClick={() => postcodeRef.current?.focus()}>Change postcode</Button>
          </div>
        </Notice>
      )}

      {phase === 'failed' && (
        <Notice variant="error" title="We are still checking">
          <p>We could not check delivery just now. Nothing has been confirmed yet, and nothing has been booked.</p>
          <div className="actions">
            <a className="btn btn-primary" href="#help">Talk to a person</a>
            <Button onClick={() => void run(filter)}>Check again</Button>
          </div>
        </Notice>
      )}

      {phase === 'results' && data && counts && (
        <section id="results" aria-labelledby="results-h">
          <h2 id="results-h">Appliances you can have delivered</h2>
          <OfferFilterChips counts={counts} active={filter} onSelect={(f) => void run(f)} />
          <p role="status" className="sh-sm">{data.offers.length} appliances shown.</p>
          {data.hidden_count > 0 && (
            <div className="notice">
              <span className="icon-dot" aria-hidden="true">i</span>
              <div className="flex-1">
                <p className="notice-title">Some appliances are not shown</p>
                <p>Some appliances are not shown because they cannot be delivered to this postcode or are not available in your area.</p>
                <details className="sh-details">
                  <summary>Why</summary>
                  <p>The reasons come from our delivery and catalogue rules for your postcode. We never show an appliance that we cannot deliver to you.</p>
                </details>
              </div>
            </div>
          )}
          <div className="sh-grid3">
            {data.offers.map((o) => (
              <OfferCard
                key={o.sku}
                offer={o}
                locale={locale}
                onChooseWindow={(offer) => choose(offer, ROUTES.deliveryWindow)}
                onCheckFit={(offer) => choose(offer, ROUTES.fitCheck)}
              />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
