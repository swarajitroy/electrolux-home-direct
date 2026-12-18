export type Role = 'customer' | 'care' | 'crew' | 'admin' | 'system';

export interface AuthUser {
  id: number | string;
  email: string;
  display_name: string;
  role: Role;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  expires_at: string;
  user: AuthUser;
}
