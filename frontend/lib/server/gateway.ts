import type { Credentials, Identity, Tokens } from '../contracts';

export class ApiError extends Error {
  constructor(public readonly status: number, public readonly code?: string) { super(`API HTTP ${status}`); }
}

export const demoMode = () => (process.env.OLIVESMART_MODE ?? 'demo') === 'demo';

function gatewayUrl(path: string): URL {
  const base = process.env.OLIVESMART_GATEWAY_URL;
  if (process.env.OLIVESMART_MODE !== 'gateway' || !base) throw new ApiError(503);
  const url = new URL(base);
  if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password ||
      url.pathname !== '/' || url.search || url.hash) throw new ApiError(503);
  return new URL(path, url);
}

export type GatewayMethod = 'GET' | 'POST' | 'PUT' | 'DELETE';
export async function gateway<T>(path: string, options: { body?: object; accessToken?: string; method?: GatewayMethod } = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(gatewayUrl(path), {
      method: options.method ?? (options.body ? 'POST' : 'GET'),
      body: options.body ? JSON.stringify(options.body) : undefined,
      headers: {
        Accept: 'application/json',
        ...(options.body && { 'Content-Type': 'application/json' }),
        ...(options.accessToken && { Authorization: `Bearer ${options.accessToken}` }),
      },
      cache: 'no-store',
      redirect: 'error',
      signal: AbortSignal.timeout(path.includes('/forecasts') ? 65000 : 8000),
    });
  } catch {
    throw new ApiError(503);
  }
  if (!response.ok) {
    const failure = await response.json().catch(() => ({}));
    const code = failure && typeof failure.code === 'string' && /^[a-z_]{1,60}$/.test(failure.code) ? failure.code : undefined;
    throw new ApiError([502, 503, 504].includes(response.status) || response.status < 500 ? response.status : 503, code);
  }
  if (response.status === 204) return undefined as T;
  try {
    return await response.json() as T;
  } catch {
    throw new ApiError(503);
  }
}

export const login = (body: Credentials) => gateway<Tokens>('/api/auth/login', { body });
export const identity = (accessToken: string) => gateway<Identity>('/api/auth/me', { accessToken });
export const refresh = (refreshToken: string) => gateway<Tokens>('/api/auth/refresh', { body: { refreshToken } });
export const revoke = (refreshToken: string) => gateway<void>('/api/auth/logout', { body: { refreshToken } });
