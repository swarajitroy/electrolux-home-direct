import './order.css';

export type ChipTone = 'ok' | 'prog' | 'attn' | 'prob' | 'info';

const ICON: Record<ChipTone, string> = { ok: '\u2713', prog: '\u25D7', attn: '!', prob: '\u00D7', info: 'i' };

/** Icon plus text on every chip; colour is never the only signal. */
export function Chip({ tone, children }: { tone: ChipTone; children: string }) {
  return (
    <span className={`od-chip od-${tone}`}>
      <span className="icon-dot" aria-hidden="true">{ICON[tone]}</span>
      {children}
    </span>
  );
}
