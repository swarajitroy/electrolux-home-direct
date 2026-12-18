import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AddOnServices } from '../components/shopper/AddOnServices';
import { FitForm } from '../components/shopper/FitForm';
import { FitResultPanel } from '../components/shopper/FitResultPanel';
import { EMPTY_FIT_FORM, parseMm, validateFit, type FitErrors } from '../components/shopper/fitValidation';
import { Button } from '../components/ui/Button';
import { HelpBand } from '../components/ui/HelpBand';
import { Notice } from '../components/ui/Notice';
import { StepIndicator } from '../components/ui/StepIndicator';
import { ApiError } from '../lib/api-client';
import { createQuote } from '../lib/api/checkout';
import { createFitCheck } from '../lib/api/fit';
import { useConfig } from '../lib/config-context';
import { formatWindow } from '../lib/format';
import { updateShopping, useShopping } from '../lib/shopping-state';
import { ROUTES } from '../routes';
import type { FitFormValues } from '../types';
import '../components/shopper/shopper.css';

const FIT_LABEL = { fits: 'It should fit', fits_with_kit: 'It should fit with an install kit', does_not_fit: 'It may not fit this space' } as const;

export default function FitCheckPage() {
  const shop = useShopping();
  const { config } = useConfig();
  const navigate = useNavigate();
  const locale = config?.locale ?? 'en';
  const [values, setValues] = useState<FitFormValues>(() => ({
    ...EMPTY_FIT_FORM,
    width: shop.width,
    height: shop.height,
    depth: shop.depth,
    ...(shop.fitForm ?? {}),
  }));
  const [errors, setErrors] = useState<FitErrors>({ list: [], byField: {} });
  const [busy, setBusy] = useState(false);
  const [quoting, setQuoting] = useState(false);
  const [photos, setPhotos] = useState<string[]>([]);
  const [problem, setProblem] = useState<{ title: string; text: string; gone?: boolean } | null>(null);

  useEffect(() => {
    updateShopping({ fitForm: values });
  }, [values]);

  const product = shop.product;
  const chosen = shop.window;
  if (!product || !chosen) {
    return (
      <div>
        <StepIndicator current={3} />
        <h1>Check that it fits</h1>
        <Notice title="Choose an appliance and a window first">
          <p>Your fit result is saved with the appliance and window you chose.</p>
          <div className="actions"><Button variant="primary" to={ROUTES.home}>Back to appliances</Button></div>
        </Notice>
      </div>
    );
  }
  const windowText = formatWindow(chosen.starts_at, chosen.ends_at, locale);

  async function onCheck() {
    const found = validateFit(values);
    setErrors(found);
    if (found.list.length > 0 || !product) return;
    setBusy(true);
    setProblem(null);
    try {
      const res = await createFitCheck({
        sku: product.sku,
        method: photos.length > 0 ? 'photo_assisted' : 'manual',
        cutout_width_mm: parseMm(values.width) ?? 0,
        cutout_height_mm: parseMm(values.height) ?? 0,
        cutout_depth_mm: parseMm(values.depth) ?? 0,
        door_swing_clear: true,
        ventilation_gap_mm: parseMm(values.clearance) ?? undefined,
        doorway_width_mm: parseMm(values.doorway) ?? undefined,
        has_stairs: values.stairs === 'stairs',
        has_lift: values.lift === 'yes',
      });
      const extra = res.result === 'fits_with_kit' && !shop.services.includes('installation') ? { services: [...shop.services, 'installation' as const] } : {};
      updateShopping({
        fit: { id: res.id, result: res.result, reasons: res.reasons, doorway: values.doorway },
        fitForm: values,
        ...extra,
      });
      document.getElementById('fit-result')?.scrollIntoView?.();
    } catch {
      setProblem({ title: 'We could not check the fit', text: 'Nothing was saved. Check your connection and try again. You can also continue without a fit result.' });
    } finally {
      setBusy(false);
    }
  }

  async function onReview() {
    if (!product || !chosen) return;
    setQuoting(true);
    setProblem(null);
    try {
      const quote = await createQuote({
        postcode: shop.postcode.trim(),
        sku: product.sku,
        window_id: chosen.id,
        services: { installation: shop.services.includes('installation'), haul_away: shop.services.includes('haul_away') },
        fit_check_id: shop.fit?.id ?? null,
      });
      updateShopping({ quote, quotedAt: new Date().toISOString() });
      navigate(ROUTES.checkout);
    } catch (err) {
      if (err instanceof ApiError && err.detail === 'CAPACITY_UNAVAILABLE') {
        setProblem({ title: 'That window is no longer available', text: 'Nothing has been booked. Choose another window. Your services and measurements are kept.', gone: true });
      } else {
        setProblem({ title: 'We could not prepare your order', text: 'Nothing has been booked or charged. Try again, or contact support.' });
      }
    } finally {
      setQuoting(false);
    }
  }

  return (
    <div>
      <nav className="crumb" aria-label="Breadcrumb">
        <ol className="m-0 flex list-none gap-2 p-0">
          <li><Link to={ROUTES.home}>Find an appliance</Link></li>
          <li><Link to={ROUTES.deliveryWindow}>/ Delivery window</Link></li>
          <li aria-current="page">/ Fit and add-ons</li>
        </ol>
      </nav>
      <StepIndicator current={3} />
      <h1>Check that it fits</h1>
      <p>Measure the space and the route to it. A result never stops you buying.</p>
      <p className="sh-sm">You are signed in. Your postcode and chosen window are kept: {windowText}.</p>

      <div className="sh-grid2">
        <div>
          <FitForm values={values} errors={errors} busy={busy} onChange={(p) => setValues((v) => ({ ...v, ...p }))} onSubmit={() => void onCheck()} onPhotos={setPhotos} />
          {shop.fit && <FitResultPanel result={shop.fit.result} reasons={shop.fit.reasons} values={values} />}
        </div>
        <aside className="sh-summary" aria-labelledby="sum-h">
          <h2 id="sum-h">Your selection</h2>
          <div className="sb">
            <div className="sh-row"><span>Appliance</span><span className="amt">{product.name}</span></div>
            <div className="sh-row"><span>Window</span><span className="amt">{windowText}</span></div>
            <div className="sh-row"><span>Fit result</span><span className="amt">{shop.fit ? FIT_LABEL[shop.fit.result] : 'Not checked yet'}</span></div>
            <p className="sh-cap">Prices appear in the order summary, exactly as our system returns them.</p>
          </div>
        </aside>
      </div>

      {problem && (
        <Notice variant="error" title={problem.title}>
          <p>{problem.text}</p>
          {problem.gone && <div className="actions"><Button variant="primary" to={ROUTES.deliveryWindow}>Choose another window</Button></div>}
        </Notice>
      )}

      <AddOnServices selected={shop.services} busy={quoting} onChange={(s) => updateShopping({ services: s })} onSubmit={() => void onReview()}>
        {shop.fit?.result === 'fits_with_kit' && <p className="sh-sm">Installation is suggested because your fit result needs an install kit.</p>}
      </AddOnServices>
      <HelpBand shares="step: Fit and add-ons, postcode, selected window and any message shown on this page" />
    </div>
  );
}
