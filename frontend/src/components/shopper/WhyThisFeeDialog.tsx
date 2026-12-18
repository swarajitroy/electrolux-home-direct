import { useEffect, useRef, type KeyboardEvent } from 'react';
import type { FeeExplanation } from '../../types';
import './shopper.css';

interface Props {
  amount: string;
  explanation: FeeExplanation;
  onClose: () => void;
}

/** Modal: focus goes to the heading, Tab stays inside, Escape closes and focus returns to the opener. */
export function WhyThisFeeDialog({ amount, explanation, onClose }: Props) {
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
    const items = Array.from(box.current.querySelectorAll<HTMLElement>('button'));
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
      <div className="sh-dialog" role="dialog" aria-modal="true" aria-labelledby="fee-dlg" ref={box}>
        <div className="sh-dialog-head">
          <h2 id="fee-dlg" className="h3" tabIndex={-1} ref={heading}>Why this fee</h2>
          <button type="button" className="btn" aria-label="Close fee explanation" onClick={onClose}>Close</button>
        </div>
        <dl className="sh-rec">
          <div><dt>Fee</dt><dd>Delivery fee</dd></div>
          <div><dt>Amount</dt><dd>{amount}</dd></div>
        </dl>
        <p>{explanation.text}</p>
        <p className="sh-cap">Rule name and version: {explanation.rule_name}, version {explanation.version}</p>
        <div className="actions"><button type="button" className="btn btn-primary" onClick={onClose}>Close</button></div>
      </div>
    </div>
  );
}
