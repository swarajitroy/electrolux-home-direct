import { useEffect, useMemo } from 'react';
import { sandboxUrl } from '../../lib/api-client';
import './shopper.css';

interface Props {
  /** Receives the provider token. The page never sees card data. */
  onToken: (token: string) => void;
  /** Changing the key remounts the frame, e.g. for "Try another card". */
  frameKey?: number;
  /** The origin messages must come from; defaults to the origin of the frame's own address. */
  expectedOrigin?: string;
}

interface MessageLike {
  origin: string;
  data: unknown;
}

/** Accepts only `{type: 'psp.token', token}` from the expected origin. Anything else is ignored. */
export function tokenFromMessage(event: MessageLike, expectedOrigin: string): string | null {
  if (event.origin !== expectedOrigin) return null;
  const data = event.data;
  if (typeof data !== 'object' || data === null) return null;
  const { type, token } = data as { type?: unknown; token?: unknown };
  return type === 'psp.token' && typeof token === 'string' && token.length > 0 ? token : null;
}

export function PaymentFrame({ onToken, frameKey = 0, expectedOrigin }: Props) {
  const origin = expectedOrigin ?? window.location.origin;
  const src = useMemo(() => `${sandboxUrl('/psp/hosted-fields')}?origin=${encodeURIComponent(window.location.origin)}`, []);

  useEffect(() => {
    function onMessage(event: MessageEvent) {
      const token = tokenFromMessage(event, origin);
      if (token) onToken(token);
    }
    window.addEventListener('message', onMessage);
    return () => window.removeEventListener('message', onMessage);
  }, [onToken, origin]);

  return (
    <div className="panel">
      <h3 className="panel-head">Card details</h3>
      <div className="panel-body" role="group" aria-label="Payment provider fields">
        <p>Card details are entered securely with our payment provider.</p>
        <iframe key={frameKey} className="sh-frame" title="Payment provider card fields" src={src} />
        <p className="sh-sm">Card number, expiry and security code are collected inside the payment provider's own fields. This page never reads, stores or shows them.</p>
      </div>
    </div>
  );
}
