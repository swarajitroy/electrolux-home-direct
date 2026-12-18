import { api } from '../api-client';
import type {
  DeliveryEvidenceRequest,
  DeliveryEvidenceResponse,
  DispatchResponse,
  EvidenceStatus,
  FulfilmentOrder,
  JobSheet,
  ListResponse,
  OrderSummary,
} from '../../types';

export function listOrders(): Promise<ListResponse<OrderSummary>> {
  return api.get<ListResponse<OrderSummary>>('/orders');
}

export function getOrder(orderId: string): Promise<FulfilmentOrder> {
  return api.get<FulfilmentOrder>(`/orders/${orderId}`);
}

export function getJobSheet(orderId: string): Promise<JobSheet> {
  return api.get<JobSheet>(`/orders/${orderId}/job-sheet`);
}

export function postDispatchScan(orderId: string, serialNumber: string): Promise<DispatchResponse> {
  return api.post<DispatchResponse>(`/orders/${orderId}/dispatch-scans`, { serial_number: serialNumber });
}

export function postDeliveryEvidence(orderId: string, body: DeliveryEvidenceRequest): Promise<DeliveryEvidenceResponse> {
  return api.post<DeliveryEvidenceResponse>(`/orders/${orderId}/delivery-evidence`, body);
}

export function getEvidenceStatus(orderId: string): Promise<EvidenceStatus> {
  return api.get<EvidenceStatus>(`/orders/${orderId}/evidence`);
}
