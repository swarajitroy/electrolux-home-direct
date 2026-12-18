import { api } from '../api-client';
import type { AssetResponse } from '../../types';

/** GET /orders/{id}/asset. 404 means the order has no asset yet. */
export function getOrderAsset(orderId: string): Promise<AssetResponse> {
  return api.get<AssetResponse>(`/orders/${orderId}/asset`);
}
