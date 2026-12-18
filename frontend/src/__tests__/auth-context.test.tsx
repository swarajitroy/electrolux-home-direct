import { act, renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { getToken, setToken } from '../lib/api-client';
import { AuthProvider, useAuth } from '../lib/auth-context';
import { jsonResponse } from './render';

afterEach(() => vi.restoreAllMocks());
const wrapper = ({ children }: { children: ReactNode }) => <AuthProvider>{children}</AuthProvider>;
const user = { id: 1, email: 'daniel@homedirect.test', display_name: 'Daniel', role: 'customer' as const };

describe('auth-context', () => {
  it('logs in, stores the token in sessionStorage and logs out', async () => {
    const spy = vi.spyOn(globalThis, 'fetch').mockImplementation(async (url) =>
      String(url).endsWith('/auth/login')
        ? jsonResponse({ access_token: 't1', token_type: 'Bearer', expires_at: 'x', user })
        : jsonResponse(null, 204),
    );
    const { result } = renderHook(() => useAuth(), { wrapper });
    await act(async () => {
      await result.current.login('daniel@homedirect.test', 'pw');
    });
    expect(result.current.user?.role).toBe('customer');
    expect(getToken()).toBe('t1');
    await act(async () => {
      await result.current.logout();
    });
    expect(result.current.user).toBeNull();
    expect(getToken()).toBeNull();
    expect(spy.mock.calls.map((c) => String(c[0]))).toContain('/api/v1/auth/logout');
  });

  it('restores the session from a stored token via /auth/me', async () => {
    setToken('t2');
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () => jsonResponse(user));
    const { result } = renderHook(() => useAuth(), { wrapper });
    await waitFor(() => expect(result.current.user?.email).toBe(user.email));
  });

  it('drops an invalid stored token', async () => {
    setToken('bad');
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () => jsonResponse({ detail: 'x' }, 401));
    const { result } = renderHook(() => useAuth(), { wrapper });
    await waitFor(() => expect(result.current.loading).toBe(false));
    expect(result.current.user).toBeNull();
    expect(getToken()).toBeNull();
  });
});
