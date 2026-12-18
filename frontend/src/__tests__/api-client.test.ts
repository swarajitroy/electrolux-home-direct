import { afterEach, describe, expect, it, vi } from 'vitest';
import { API_BASE, ApiError, api, idempotencyHeaders, sandboxUrl, setToken } from '../lib/api-client';
import { jsonResponse } from './render';

afterEach(() => vi.restoreAllMocks());

function mockFetch(res: Response) {
  return vi.spyOn(globalThis, 'fetch').mockImplementation(async () => res.clone());
}

describe('api-client', () => {
  it('uses the /api/v1 base and never doubles the prefix', async () => {
    const spy = mockFetch(jsonResponse({ ok: true }));
    await api.get('/orders');
    await api.get(`${API_BASE}/orders`);
    expect(API_BASE).toBe('/api/v1');
    expect(spy.mock.calls[0][0]).toBe('/api/v1/orders');
    expect(spy.mock.calls[1][0]).toBe('/api/v1/orders');
    expect(String(spy.mock.calls[0][0])).not.toContain('/api/v1/api');
  });

  it('sends the bearer token', async () => {
    setToken('abc');
    const spy = mockFetch(jsonResponse({}));
    await api.get('/auth/me');
    const headers = spy.mock.calls[0][1]?.headers as Record<string, string>;
    expect(headers.Authorization).toBe('Bearer abc');
  });

  it('throws ApiError with status and detail', async () => {
    mockFetch(jsonResponse({ detail: 'CAPACITY_UNAVAILABLE' }, 409));
    const err = await api.post('/orders', {}).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect((err as ApiError).status).toBe(409);
    expect((err as ApiError).detail).toBe('CAPACITY_UNAVAILABLE');
  });

  it('joins validation error messages', async () => {
    mockFetch(jsonResponse({ detail: [{ msg: 'a' }, { msg: 'b' }] }, 422));
    const err = (await api.post('/x', {}).catch((e: unknown) => e)) as ApiError;
    expect(err.detail).toBe('a; b');
  });

  it('adds the Idempotency-Key header and JSON content type', async () => {
    const spy = mockFetch(jsonResponse({}));
    await api.post('/orders', { a: 1 }, { idempotencyKey: 'k-1' });
    const headers = spy.mock.calls[0][1]?.headers as Record<string, string>;
    expect(headers['Idempotency-Key']).toBe('k-1');
    expect(headers['Content-Type']).toBe('application/json');
    expect(Object.keys(idempotencyHeaders())).toEqual(['Idempotency-Key']);
  });

  it('sends multipart without a JSON content type', async () => {
    const spy = mockFetch(jsonResponse({ reference: 'r' }));
    const form = new FormData();
    form.append('file', new Blob(['x']), 'a.jpg');
    await api.postForm('/evidence/uploads', form);
    const init = spy.mock.calls[0][1];
    expect(init?.body).toBe(form);
    expect((init?.headers as Record<string, string>)['Content-Type']).toBeUndefined();
  });

  it('handles 204 and network failure', async () => {
    mockFetch(jsonResponse(null, 204));
    await expect(api.post('/auth/logout')).resolves.toBeUndefined();
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('down'));
    await expect(api.get('/x')).rejects.toMatchObject({ status: 0 });
  });

  it('builds sandbox URLs under the base', () => {
    expect(sandboxUrl('/psp/terms')).toBe('/api/v1/sandbox/psp/terms');
  });
});
