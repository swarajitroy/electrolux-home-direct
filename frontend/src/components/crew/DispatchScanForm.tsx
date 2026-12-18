import { useState, type FormEvent } from 'react';
import { ApiError } from '../../lib/api-client';
import { postDispatchScan } from '../../lib/api/fulfilment';
import type { DispatchResponse } from '../../types';
import { StatusBadge } from './StatusBadge';
import './crew.css';

interface Props {
  orderId: string;
  /** Name of the order line shown in the confirmation, as the job sheet returns it. */
  lineLabel: string;
  onRecorded: (result: DispatchResponse) => void;
  onReportProblem: () => void;
  /** Test seam; defaults to the real endpoint. */
  scan?: (orderId: string, serial: string) => Promise<DispatchResponse>;
}

type Phase = 'enter' | 'check' | 'sending' | 'recorded';

export function DispatchScanForm({ orderId, lineLabel, onRecorded, onReportProblem, scan = postDispatchScan }: Props) {
  const [serial, setSerial] = useState('');
  const [phase, setPhase] = useState<Phase>('enter');
  const [error, setError] = useState<string | null>(null);
  const [problem, setProblem] = useState<{ title: string; text: string; code: string } | null>(null);

  function submit(e: FormEvent) {
    e.preventDefault();
    setProblem(null);
    if (!serial.trim()) {
      setError('Enter or scan the serial number.');
      return;
    }
    setError(null);
    setPhase('check');
  }

  async function send() {
    setPhase('sending');
    setProblem(null);
    try {
      const result = await scan(orderId, serial.trim());
      setPhase('recorded');
      onRecorded(result);
    } catch (err) {
      setPhase('enter');
      if (err instanceof ApiError && err.detail === 'SERIAL_MISMATCH') {
        setProblem({
          title: 'Serial number does not match',
          text: 'The serial number does not match this order line. Nothing was changed. Check the label and scan again, or report a problem.',
          code: 'SERIAL_MISMATCH',
        });
      } else if (err instanceof ApiError && err.status === 422) {
        setError('That serial number is not in a valid format. Check the label and try again.');
      } else {
        setProblem({
          title: 'The scan was not recorded',
          text: 'Nothing was changed. Try again, or report a problem.',
          code: err instanceof ApiError ? err.detail : 'NETWORK_ERROR',
        });
      }
    }
  }

  if (phase === 'recorded') {
    return (
      <p role="status" className="cw-sm">
        <StatusBadge tone="ok">Scan recorded</StatusBadge> Serial recorded against the order line. The appliance is linked to the customer after dispatch.
      </p>
    );
  }

  if (phase === 'check' || phase === 'sending') {
    return (
      <div aria-labelledby="chk-h" role="group">
        <h3 id="chk-h" className="h3">Check before you send: serial</h3>
        <dl className="cw-rec">
          <div><dt>Serial number</dt><dd>{serial.trim()}</dd></div>
          <div><dt>Order line</dt><dd>{lineLabel}</dd></div>
        </dl>
        <div className="actions">
          <button type="button" className="btn btn-primary" disabled={phase === 'sending'} onClick={() => void send()}>
            {phase === 'sending' ? 'Sending…' : 'Send'}
          </button>
          <button type="button" className="btn" disabled={phase === 'sending'} onClick={() => setPhase('enter')}>Edit</button>
        </div>
      </div>
    );
  }

  return (
    <div>
      <form onSubmit={submit} noValidate>
        <div className={`cw-field field${error ? ' err' : ''}`}>
          <label htmlFor="serial">Serial number of the appliance</label>
          <p className="help-text" id="serial-help">Scan the serial label on the appliance, or type it in.</p>
          <input
            type="text"
            id="serial"
            name="serial"
            className="cw-input"
            autoComplete="off"
            aria-required="true"
            aria-describedby={error ? 'serial-help serial-err' : 'serial-help'}
            aria-invalid={error ? true : undefined}
            value={serial}
            onChange={(e) => setSerial(e.target.value)}
          />
          {error && <p id="serial-err" className="errmsg" role="alert">Error: {error}</p>}
        </div>
        <div className="actions">
          <button type="submit" className="btn btn-primary">Scan serial number</button>
        </div>
      </form>
      {problem && (
        <div className="notice notice-error" role="alert">
          <span className="icon-dot" aria-hidden="true">!</span>
          <div className="flex-1">
            <p className="notice-title"><StatusBadge tone="attn">Needs attention</StatusBadge> {problem.title}</p>
            <p>{problem.text}</p>
            <p className="cw-cap">Reference: {problem.code}</p>
            <div className="actions">
              <button type="button" className="btn btn-primary" onClick={() => { setProblem(null); setSerial(''); }}>Scan again</button>
              <button type="button" className="btn" onClick={onReportProblem}>Report a problem</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
