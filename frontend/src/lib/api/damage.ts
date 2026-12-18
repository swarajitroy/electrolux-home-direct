import { api } from '../api-client';
import type { DamageCase, DamageCaseRequest, DecisionChannel, PolicyDecision } from '../../types';

/** POST /damage-cases (Idempotency-Key required). */
export function createDamageCase(body: DamageCaseRequest, key: string): Promise<DamageCase> {
  return api.post<DamageCase>('/damage-cases', body, { idempotencyKey: key });
}

/** GET /damage-cases/{id} */
export function getDamageCase(caseId: string): Promise<DamageCase> {
  return api.get<DamageCase>(`/damage-cases/${caseId}`);
}

/** POST /damage-cases/{id}/evaluations: records a decision; it never starts a remedy. */
export function evaluateDamageCase(caseId: string, channel: DecisionChannel): Promise<PolicyDecision> {
  return api.post<PolicyDecision>(`/damage-cases/${caseId}/evaluations`, { channel });
}
