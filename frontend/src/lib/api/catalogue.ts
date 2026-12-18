import { api } from '../api-client';
import type { EligibilityRequest, EligibilityResponse } from '../../types';

/** POST /catalogue/eligibility. Filtering is always a new server call; the client never filters. */
export function checkEligibility(body: EligibilityRequest, signal?: AbortSignal): Promise<EligibilityResponse> {
  return api.post<EligibilityResponse>('/catalogue/eligibility', body, { signal });
}
