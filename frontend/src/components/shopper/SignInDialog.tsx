import { useEffect, useRef, type KeyboardEvent } from 'react';
import { Link } from 'react-router-dom';
import { ROUTES } from '../../routes';
import { Button } from '../ui/Button';
import './shopper.css';

interface Props {
  /** Where the login page sends the shopper back to. */
  returnTo: string;
  onClose: () => void;
}

/** Modal: focus moves to the heading on open and back to the opener on close; Escape closes. */
export function SignInDialog({ returnTo, onClose }: Props) {
  const heading = useRef<HTMLHeadingElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const opener = useRef<Element | null>(document.activeElement);

  useEffect(() => {
    heading.current?.focus();
    const el = opener.current;
    return () => {
      if (el instanceof HTMLElement) el.focus();
    };
  }, []);

  function onKey(e: KeyboardEvent) {
    if (e.key === 'Escape') {
      onClose();
      return;
    }
    if (e.key !== 'Tab' || !box.current) return;
    const items = Array.from(box.current.querySelectorAll<HTMLElement>('button, a[href]'));
    if (items.length === 0) return;
    const first = items[0];
    const last = items[items.length - 1];
    if (e.shiftKey && (document.activeElement === first || document.activeElement === heading.current)) {
      e.preventDefault();
      last.focus();
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault();
      first.focus();
    }
  }

  return (
    <div className="sh-scrim" onKeyDown={onKey}>
      <div className="sh-dialog" role="dialog" aria-modal="true" aria-labelledby="dlg-h" ref={box}>
        <div className="sh-dialog-head">
          <h2 id="dlg-h" className="h3" tabIndex={-1} ref={heading}>Sign in to continue</h2>
          <Button aria-label="Close sign-in dialog" onClick={onClose}>Close</Button>
        </div>
        <p>You can look at appliances and delivery windows without an account. Signing in is needed before we save your measurements or create a quote. Your postcode, window and measurements are kept for this session.</p>
        <div className="actions">
          <Link className="btn btn-primary" to={ROUTES.login} state={{ from: returnTo }}>Sign in</Link>
        </div>
        <p className="sh-sm">No account yet? <Link to={ROUTES.login} state={{ from: returnTo }}>Go to the sign-in page</Link>.</p>
      </div>
    </div>
  );
}
