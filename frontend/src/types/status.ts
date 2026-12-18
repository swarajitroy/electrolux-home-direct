/** GET /orders/{id}/status (FR-014). Every value is shown as the server returns it. */

export type CollectionState = 'collected' | 'declined' | 'exceptioned' | 'not_requested';

export interface CollectionStatus {
  status: CollectionState;
  label: string;
}

export interface StatusAsset {
  asset_id: string;
  serial_number: string;
  registration_status: string;
}

export type MessageKind = 'reminder' | 'eta' | 'delayed' | 'delivered';

export interface StatusMessage {
  kind: MessageKind | string;
  channel: string;
  status: string;
  body: string;
  sent_at: string | null;
}

export interface OrderStatus {
  order_id: string;
  order_reference: string;
  order_status: string;
  delivered_at: string | null;
  collection: CollectionStatus | null;
  asset: StatusAsset | null;
  payment_status: string;
  payment_label: 'Payment due' | 'Paid' | 'Payment problem' | string;
  messages: StatusMessage[];
  needs_attention: boolean;
}
