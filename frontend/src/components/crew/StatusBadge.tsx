import './crew.css';

export type BadgeTone = 'ok' | 'prog' | 'attn' | 'prob' | 'info';

const ICON: Record<BadgeTone, string> = { ok: '\u2713', prog: '\u25D7', attn: '!', prob: '\u00D7', info: 'i' };

/** Icon plus text on every badge; colour is never the only signal. */
export function StatusBadge({ tone, children }: { tone: BadgeTone; children: string }) {
  return (
    <span className={`cw-chip cw-${tone}`}>
      <span className="icon-dot" aria-hidden="true">{ICON[tone]}</span>
      {children}
    </span>
  );
}

const ORDER_STATUS: Record<string, string> = {
  draft: 'Order started',
  authorized: 'Payment approved',
  created: 'Order created',
  capacity_reserved: 'Delivery booked (capacity reserved)',
  job_sheet_issued: 'Job sheet issued',
  dispatched: 'Dispatched',
  delivered: 'Delivered',
  delivery_exception: 'Delivery needs attention',
};

export function orderStatusLabel(status: string): string {
  return ORDER_STATUS[status] ?? status.replace(/_/g, ' ');
}

export function jobSheetStatusLabel(status: string | null): string {
  if (status === 'sent') return 'Ready for the crew';
  if (status === 'ready') return 'Ready to send';
  if (status === 'failed') return 'Needs attention';
  return status ?? 'Not issued';
}

export function JobSheetStatusBadge({ status }: { status: string | null }) {
  const tone: BadgeTone = status === 'failed' ? 'attn' : status === 'sent' ? 'prog' : 'info';
  return <StatusBadge tone={tone}>{jobSheetStatusLabel(status)}</StatusBadge>;
}

/** Payment status as the system names it: due, paid or a problem. No capture control exists. */
export function PaymentBadge({ status }: { status: string }) {
  if (status === 'captured') return <StatusBadge tone="ok">Paid</StatusBadge>;
  if (status === 'capture_failed' || status === 'declined' || status === 'failed') return <StatusBadge tone="attn">Payment problem</StatusBadge>;
  return <StatusBadge tone="prog">Payment due</StatusBadge>;
}

export function RegistrationBadge({ status }: { status: string }) {
  if (status === 'registered') return <StatusBadge tone="ok">Registered</StatusBadge>;
  if (status === 'registration_failed') return <StatusBadge tone="attn">Registration problem</StatusBadge>;
  return <StatusBadge tone="prog">Registering</StatusBadge>;
}

export const FIT_LABEL: Record<string, string> = {
  fits: 'Fits',
  fits_with_kit: 'Fits with kit',
  does_not_fit: 'May not fit',
};

export const HAUL_LABEL: Record<string, string> = {
  collected: 'Collected',
  declined: 'Declined',
  exceptioned: 'Could not collect',
  not_requested: 'Not requested',
};
