import { useCallback, useState } from 'react';
import { ApiError } from '../../lib/api-client';
import { evaluateDamageCase } from '../../lib/api/damage';
import type { DecisionChannel, PolicyDecision } from '../../types';
import { Chip } from '../order/Chip';
import '../order/order.css';

export type DecisionState =
  | { state: 'idle' }
  | { state: 'loading' }
  | { state: 'ready'; decision: PolicyDecision }
  | { state: 'pending' }
  | { state: 'precondition'; code: string }
  | { state: 'checking' };

/** Requests a decision. Failures never produce an outcome: the report stays saved. */
export function useDecision(caseId: string | null, channel: DecisionChannel) {
  const [decision, setDecision] = useState<DecisionState>({ state: 'idle' });
  const request = useCallback(async () => {
    if (!caseId) return;
    setDecision({ state: 'loading' });
    try {
      setDecision({ state: 'ready', decision: await evaluateDamageCase(caseId, channel) });
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) setDecision({ state: 'precondition', code: err.detail });
      else if (err instanceof ApiError && err.status >= 500) setDecision({ state: 'pending' });
      else setDecision({ state: 'checking' });
    }
  }, [caseId, channel]);
  return { decision, request };
}

interface Props {
  state: DecisionState;
  /** Staff see the technical reference; customers never do. */
  staff: boolean;
  onRetry: () => void;
  editHref?: string;
}

/** Non-outcome states of the decision check. */
export function DecisionProblem({ state, staff, onRetry, editHref }: Props) {
  if (state.state === 'loading') return <p role="status" className="sh-sm">Checking your report…</p>;
  if (state.state === 'pending') {
    return (
      <div className="notice" role="status">
        <span className="icon-dot" aria-hidden="true">!</span>
        <div className="flex-1">
          <p className="notice-title"><Chip tone="attn">Decision pending</Chip> We could not complete the check</p>
          <p>We could not complete the check. Your report is saved. We will not guess at a decision. Contact support if you do not hear from us.</p>
          <a className="btn btn-primary" href="#help">Contact support</a>
        </div>
      </div>
    );
  }
  if (state.state === 'precondition') {
    return (
      <div className="notice notice-error" role="alert">
        <span className="icon-dot" aria-hidden="true">!</span>
        <div className="flex-1">
          <p className="notice-title">This report cannot be checked yet</p>
          <p>A damage report must refer to an item that has been delivered. Edit the report, or contact support.</p>
          {staff && <p className="sh-cap">Reference: {state.code} (shown to staff only)</p>}
          <div className="od-actions">
            {editHref && <a className="btn btn-primary" href={editHref}>Edit the report</a>}
            <a className="btn" href="#help">Contact support</a>
          </div>
        </div>
      </div>
    );
  }
  if (state.state === 'checking') {
    return (
      <div className="notice" role="status">
        <span className="icon-dot" aria-hidden="true">!</span>
        <div className="flex-1">
          <p className="notice-title"><Chip tone="attn">Checking</Chip> We are still checking</p>
          <p>We are still checking this. Nothing has been confirmed yet.</p>
          <button type="button" className="btn btn-primary" onClick={onRetry}>Check again</button>
        </div>
      </div>
    );
  }
  return null;
}
