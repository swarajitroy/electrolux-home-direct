import type { PolicyDecision } from '../../types';
import '../order/order.css';

/** What we used, the rule and its version, the legal-rights statement, and what to do if you disagree. */
export function HowWeDecided({ decision, itemName }: { decision: PolicyDecision; itemName?: string }) {
  return (
    <details className="od-disc">
      <summary>How we decided</summary>
      <div>
        <ul>
          <li>What we used: item delivered{itemName ? ` (${itemName})` : ''}; reason: damaged; market and product category from your order.</li>
          <li>What rule we applied: {decision.rule_id}, version {decision.rule_version}.</li>
          <li>Your legal rights: statutory rights come first and always override any commercial rule. Where a statutory right applies, we say so here in words supplied by our rules.</li>
          <li>If you disagree: contact support and quote case {decision.case_reference}.</li>
        </ul>
      </div>
    </details>
  );
}
