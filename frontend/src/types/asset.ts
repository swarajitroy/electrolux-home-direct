export type RegistrationStatus = 'registration_pending' | 'registered' | 'registration_failed';

export interface AssetRecord {
  id: string;
  serial_number: string;
  product_sku: string;
  registration_source: string;
  registration_status: RegistrationStatus;
  customer_reference: string;
  order_reference: string;
}

export interface ServiceReference {
  status: 'found' | 'absent' | 'unavailable';
  code: string;
}

export interface AssetResponse {
  asset: AssetRecord;
  service_reference: ServiceReference;
}
