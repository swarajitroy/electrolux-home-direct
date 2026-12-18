import { api } from '../api-client';
import type { OrderStatus } from '../../types';

/** GET /orders/{id}/status */
export function getOrderStatus(orderId: string): Promise<OrderStatus> {
  return api.get<OrderStatus>(`/orders/${orderId}/status`);
}
