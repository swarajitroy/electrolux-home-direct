import { api } from '../api-client';
import type { FitCheckRequest, FitCheckResponse } from '../../types';

/** POST /fit-checks. The result is advisory and never blocks a purchase. */
export function createFitCheck(body: FitCheckRequest): Promise<FitCheckResponse> {
  return api.post<FitCheckResponse>('/fit-checks', body);
}
