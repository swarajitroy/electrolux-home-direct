import { api } from '../api-client';
import type { CapacityQuery, CapacityWindowsResponse } from '../../types';

/** POST /capacity/windows/query. Windows come back earliest first; the client does not reorder them. */
export function queryWindows(body: CapacityQuery, signal?: AbortSignal): Promise<CapacityWindowsResponse> {
  return api.post<CapacityWindowsResponse>('/capacity/windows/query', body, { signal });
}
