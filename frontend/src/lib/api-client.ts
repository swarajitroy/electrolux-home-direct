/**
 * The only network seam. API_BASE is built here once; call paths are relative to it
 * (`/orders`, never `/api/v1/orders`). Non-JSON URLs are built by sandboxUrl().
 */
export const API_BASE = import.meta.env.VITE_API_URL ?? '/api/v1';

const TOKEN_KEY = 'hd.token';

export function getToken(): string | null {
  return sessionStorage.getItem(TOKEN_KEY);
}
export function setToken(token: string): void {
  sessionStorage.setItem(TOKEN_KEY, token);
}
export function clearToken(): void {
  sessionStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  readonly status: number;
  readonly detail: string;
  /** The raw `detail` value when the server sent an object (for example EVIDENCE_INCOMPLETE with its missing list). */
  readonly detailBody: unknown;
  constructor(status: number, detail: string, detailBody?: unknown) {
    super(detail);
    this.name = 'ApiError';
    this.status = status;
    this.detail = detail;
    this.detailBody = detailBody;
  }
}

export function newIdempotencyKey(): string {
  return crypto.randomUUID();
}

/** Headers carrying an Idempotency-Key for a money or logistics command. */
export function idempotencyHeaders(key: string = newIdempotencyKey()): Record<string, string> {
  return { 'Idempotency-Key': key };
}

function withSlash(path: string): string {
  return path.startsWith('/') ? path : ['/', path].join('');
}

function withoutBase(path: string): string {
  return path === API_BASE || path.startsWith(`${API_BASE}/`) ? path.slice(API_BASE.length) : path;
}

function buildUrl(path: string): string {
  const tail = withoutBase(withSlash(path));
  return `${API_BASE}${tail}`;
}

/** URL for sandbox-only, non-JSON resources (hosted payment fields, terms). */
export function sandboxUrl(path: string): string {
  return buildUrl(['/sandbox', withSlash(path)].join(''));
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function detailFrom(body: unknown, fallback: string): string {
  if (!isRecord(body)) return fallback;
  const { detail } = body;
  if (typeof detail === 'string') return detail;
  if (isRecord(detail) && !Array.isArray(detail) && typeof detail.code === 'string') return detail.code;
  if (Array.isArray(detail)) {
    const parts = detail.map((d) => (isRecord(d) && typeof d.msg === 'string' ? d.msg : '')).filter(Boolean);
    return parts.length > 0 ? parts.join('; ') : fallback;
  }
  return fallback;
}

export interface RequestOptions {
  body?: unknown;
  form?: FormData;
  headers?: Record<string, string>;
  idempotencyKey?: string;
  signal?: AbortSignal;
}

async function request<T>(method: string, path: string, opts: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json', ...opts.headers };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (opts.idempotencyKey) headers['Idempotency-Key'] = opts.idempotencyKey;

  let payload: BodyInit | undefined;
  if (opts.form) {
    payload = opts.form; // the browser sets the multipart boundary
  } else if (opts.body !== undefined) {
    headers['Content-Type'] = 'application/json';
    payload = JSON.stringify(opts.body);
  }

  let response: Response;
  try {
    response = await fetch(buildUrl(path), { method, headers, body: payload, signal: opts.signal });
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err;
    throw new ApiError(0, 'NETWORK_ERROR');
  }

  if (response.status === 204) return undefined as T;
  const text = await response.text();
  let parsed: unknown;
  if (text) {
    try {
      parsed = JSON.parse(text);
    } catch {
      parsed = undefined;
    }
  }
  if (!response.ok) {
    const rawDetail = isRecord(parsed) ? parsed.detail : undefined;
    throw new ApiError(response.status, detailFrom(parsed, response.statusText || 'REQUEST_FAILED'), rawDetail);
  }
  return parsed as T;
}

export const api = {
  get: <T>(path: string, opts?: RequestOptions) => request<T>('GET', path, opts),
  post: <T>(path: string, body?: unknown, opts: RequestOptions = {}) => request<T>('POST', path, { ...opts, body }),
  put: <T>(path: string, body?: unknown, opts: RequestOptions = {}) => request<T>('PUT', path, { ...opts, body }),
  delete: <T>(path: string, opts?: RequestOptions) => request<T>('DELETE', path, opts),
  /** Multipart upload (evidence photos). */
  postForm: <T>(path: string, form: FormData, opts: RequestOptions = {}) => request<T>('POST', path, { ...opts, form }),
};
