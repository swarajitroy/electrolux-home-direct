import { useCallback, useEffect, useRef, useState } from 'react';
import { useParams } from 'react-router-dom';
import { DispatchScanForm } from '../components/crew/DispatchScanForm';
import { EvidenceForm, type EvidenceValues } from '../components/crew/EvidenceForm';
import { EvidenceReview, type ReviewOutcome } from '../components/crew/EvidenceReview';
import { JobSheetPanel } from '../components/crew/JobSheetPanel';
import { ReportProblemForm } from '../components/crew/ReportProblemForm';
import { orderStatusLabel, StatusBadge } from '../components/crew/StatusBadge';
import { Notice } from '../components/ui/Notice';
import { useJobReference } from '../components/layout/StaffLayout';
import { ApiError } from '../lib/api-client';
import { getJobSheet, getOrder, postDeliveryEvidence } from '../lib/api/fulfilment';
import { useConfig } from '../lib/config-context';
import type { FulfilmentOrder, JobSheet } from '../types';
import '../components/crew/crew.css';

type Load = { state: 'loading' } | { state: 'error'; status: number } | { state: 'ready'; order: FulfilmentOrder; sheet: JobSheet | null };

function missingFrom(body: unknown): string[] {
  if (typeof body === 'object' && body !== null && 'missing' in body) {
    const { missing } = body as { missing: unknown };
    if (Array.isArray(missing)) return missing.filter((m): m is string => typeof m === 'string');
  }
  return [];
}

export default function CrewJobPage() {
  const { orderId = '' } = useParams();
  const { config } = useConfig();
  const locale = config?.locale ?? 'en';
  const [load, setLoad] = useState<Load>({ state: 'loading' });
  const [scanned, setScanned] = useState(false);
  const [review, setReview] = useState<EvidenceValues | null>(null);
  const [draft, setDraft] = useState<EvidenceValues | undefined>(undefined);
  const [sending, setSending] = useState(false);
  const [outcome, setOutcome] = useState<ReviewOutcome>({ kind: 'none' });
  const reportRef = useRef<HTMLDivElement>(null);

  const refresh = useCallback(async () => {
    try {
      const [order, sheet] = await Promise.all([getOrder(orderId), getJobSheet(orderId).catch(() => null)]);
      setLoad({ state: 'ready', order, sheet });
    } catch (err) {
      setLoad({ state: 'error', status: err instanceof ApiError ? err.status : 0 });
    }
  }, [orderId]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const reference = load.state === 'ready' ? load.order.reference : null;
  useJobReference(reference);

  if (load.state === 'loading') return <p role="status">Loading the job…</p>;
  if (load.state === 'error') {
    return (
      <div>
        <h1>Your job</h1>
        <Notice variant="error" title={load.status === 404 ? 'Job not found' : 'The job could not be loaded'}>
          <p>Nothing was changed. Go back to your jobs and try again.</p>
          <p className="cw-cap">Reference: {load.status === 404 ? 'NOT_FOUND' : load.status === 403 ? 'FORBIDDEN' : 'LOAD_FAILED'}</p>
        </Notice>
      </div>
    );
  }

  const { order, sheet } = load;
  const status = order.status;
  const dispatched = scanned || status === 'dispatched' || status === 'delivered' || status === 'delivery_exception';
  const delivered = status === 'delivered' || status === 'delivery_exception' || outcome.kind === 'recorded';
  const canScan = status === 'job_sheet_issued' && !scanned;
  const notReady = !dispatched && !canScan;
  const appliance = sheet?.versions.find((v) => v.version === sheet.current_version)?.payload?.appliance;
  const lineLabel = appliance ? `${appliance.category} (${appliance.sku})` : (order.item?.sku ?? 'Order line');
  const serial = order.item?.serial_number;

  function showReport() {
    reportRef.current?.scrollIntoView?.({ block: 'start' });
    document.getElementById('prob')?.focus();
  }

  async function send() {
    if (!review) return;
    setSending(true);
    setOutcome({ kind: 'none' });
    try {
      await postDeliveryEvidence(orderId, {
        photo_references: review.photoReferences,
        signature_reference: review.signatureReference ?? '',
        haul_away_status: review.haulAwayStatus,
        ...(review.haulAwayStatus === 'exceptioned' ? { haul_away_reason: review.haulAwayReason } : {}),
      });
      const fresh = await getOrder(orderId).catch(() => null);
      setOutcome({ kind: 'recorded', paymentStatus: fresh?.payment_status ?? order.payment_status });
      if (fresh) setLoad({ state: 'ready', order: fresh, sheet });
    } catch (err) {
      if (err instanceof ApiError && err.detail === 'EVIDENCE_INCOMPLETE') {
        setOutcome({ kind: 'incomplete', missing: missingFrom(err.detailBody) });
      } else {
        setOutcome({ kind: 'error', code: err instanceof ApiError ? err.detail : 'NETWORK_ERROR' });
      }
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="crew-job">
      <nav className="cw-crumb" aria-label="Job sections">
        <ol>
          <li><a href="#sheet-h">Job sheet</a></li>
          <li><a href="#scan-h">Scan</a></li>
          <li><a href="#evidence-h">Evidence</a></li>
        </ol>
      </nav>
      <h1>Your job: deliver, install and collect</h1>
      <p>
        {delivered
          ? 'This delivery is recorded. There is nothing more to do on this job.'
          : dispatched
            ? 'One action at a time. The next action is the delivery evidence.'
            : 'One action at a time. The next action is the dispatch scan.'}
      </p>
      <p className="cw-sm">Order status: {orderStatusLabel(status)}</p>

      <section aria-labelledby="sheet-h" className="cw-section">
        {sheet ? <JobSheetPanel sheet={sheet} locale={locale} /> : (
          <Notice variant="error" title="The job sheet is not available right now">
            <p>Try again in a moment. Nothing was changed.</p>
          </Notice>
        )}
      </section>

      <section aria-labelledby="scan-h" className="cw-section">
        <h2 id="scan-h">1. Dispatch scan</h2>
        {notReady && <p className="cw-sm">The job sheet has not been issued for the crew yet, so the scan is not available.</p>}
        {canScan && (
          <DispatchScanForm orderId={orderId} lineLabel={lineLabel} onRecorded={() => setScanned(true)} onReportProblem={showReport} />
        )}
        {dispatched && !canScan && (
          <p role="status" className="cw-sm">
            <StatusBadge tone="ok">Scan recorded</StatusBadge> {serial ? `Serial ${serial} recorded against the order line.` : 'Serial recorded against the order line.'}
          </p>
        )}
      </section>

      {dispatched && !delivered && (
        <section aria-labelledby="evidence-h" className="cw-section">
          <h2 id="evidence-h">2. Delivery evidence</h2>
          {review === null ? (
            <EvidenceForm initial={draft} onReview={(v) => { setDraft(v); setReview(v); setOutcome({ kind: 'none' }); }} />
          ) : null}
        </section>
      )}
      {dispatched && !delivered && review !== null && (
        <EvidenceReview values={review} sending={sending} outcome={outcome} onSend={() => void send()} onEdit={() => { setReview(null); setOutcome({ kind: 'none' }); }} />
      )}
      {delivered && (
        <section aria-labelledby="evidence-h" className="cw-section">
          <h2 id="evidence-h">2. Delivery evidence</h2>
          {review ? (
            <EvidenceReview values={review} sending={false} outcome={outcome.kind === 'recorded' ? outcome : { kind: 'recorded', paymentStatus: order.payment_status }} onSend={() => undefined} onEdit={() => undefined} />
          ) : (
            <Notice variant="success" title="Delivery recorded">
              <p>All required evidence was received. Payment is taken at the event our system names; no action is needed from you.</p>
            </Notice>
          )}
        </section>
      )}
      {!dispatched && (
        <section aria-labelledby="evidence-h" className="cw-section">
          <h2 id="evidence-h">2. Delivery evidence</h2>
          <p className="cw-sm">Evidence is added after the dispatch scan.</p>
        </section>
      )}

      <div ref={reportRef}>
        <ReportProblemForm kind="crew" reference={order.reference} status={orderStatusLabel(status)} />
      </div>
    </div>
  );
}
