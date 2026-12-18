export type ServiceCode = 'delivery' | 'installation' | 'haul_away';

export interface CapacityQuery {
  postcode: string;
  size_class: string;
  services: ServiceCode[];
  limit?: number;
}

export interface CapacityWindow {
  id: string;
  starts_at: string;
  ends_at: string;
}

export interface CapacityWindowsResponse {
  windows: CapacityWindow[];
  message: string | null;
}
