import { api } from '../api-client';
import type { CreateOrderRequest, OrderDetail, ReservationResponse } from '../../types';

export function createOrder(body: CreateOrderRequest, key: string): Promise<OrderDetail> {
  return api.post<OrderDetail>('/orders', body, { idempotencyKey: key });
}

export function reserveCapacity(orderId: string, key: string): Promise<ReservationResponse> {
  return api.post<ReservationResponse>(`/orders/${orderId}/capacity-reservations`, undefined, { idempotencyKey: key });
}
