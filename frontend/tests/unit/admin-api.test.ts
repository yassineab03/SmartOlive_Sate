import { beforeEach, describe, expect, it, vi } from 'vitest';
import { NextRequest } from 'next/server';

const mocks = vi.hoisted(() => ({ authorized: vi.fn(), requireSession: vi.fn(), demoMode: vi.fn() }));
vi.mock('../../lib/server/sessions', () => ({ ...mocks, sessionCookie: 'olivesmart_session' }));
vi.mock('../../lib/server/gateway', async importOriginal => {
  const actual = await importOriginal<typeof import('../../lib/server/gateway')>();
  return { ...actual, demoMode: mocks.demoMode };
});
import { ApiError } from '../../lib/server/gateway';
import { GET, POST, PUT, DELETE } from '../../app/api/olivesmart/admin/[...operation]/route';

const userId = '56565656-5656-4656-8656-565656565656';
const parcelId = '11111111-1111-4111-8111-111111111111';
const identity = { id: userId, email: 'admin@example.test', displayName: 'Admin', roles: ['ADMIN'] };
const create = { displayName: ' Test ', email: ' new@example.test ', password: 'TestPassword2026!', role: 'FARMER' };
const origin = 'http://127.0.0.1:3000';
async function call(method: 'GET' | 'POST' | 'PUT' | 'DELETE', path: string, body?: unknown, customHeaders?: Record<string, string>) {
  const url = new URL(origin + '/api/olivesmart/admin/' + path);
  const request = new NextRequest(url, { method, headers: { cookie: 'olivesmart_session=test-session', ...(method !== 'GET' ? { Origin: origin, 'Content-Type': 'application/json' } : {}), ...customHeaders }, body: body === undefined ? undefined : JSON.stringify(body) });
  return ({ GET, POST, PUT, DELETE })[method](request, { params: Promise.resolve({ operation: url.pathname.split('/').slice(4) }) });
}
beforeEach(() => {
  vi.clearAllMocks(); vi.stubEnv('OLIVESMART_ORIGIN', origin);
  mocks.requireSession.mockReturnValue({ identity });mocks.demoMode.mockReturnValue(false);
  mocks.authorized.mockImplementation(async (_session, path: string) => path === '/api/auth/me' ? identity : { items: [] });
});

describe('administration API boundary', () => {
  it('lists only whitelisted resources with bounded and encoded filters', async () => {
    for (const path of ['users', `users?q=Agro%20%26%20Co&role=AGRONOMIST&page=2&size=5`, `parcels?assignedTo=${userId}`, 'parcels?assignedTo=&q=']) {
      const response = await call('GET', path);
      expect(response.status).toBe(200);expect(response.headers.get('Cache-Control')).toBe('no-store');
      expect(await response.json()).toEqual({ items: [] });
    }
    expect(mocks.authorized).toHaveBeenCalledWith(expect.anything(), '/api/auth/users?page=2&size=5&q=Agro+%26+Co&role=AGRONOMIST');
  });
  it.each(['users?other=x','users?page=0&page=1','users?page=-1','users?page=abc','users?page=1000001','users?size=0','users?size=101','users?q='+'x'.repeat(101),'users?role=ROOT','parcels?assignedTo=bad-id'])( 'rejects invalid query %s', async path => {
    expect((await call('GET', path)).status).toBe(400);
  });
  it('creates accounts without forwarding unknown fields', async () => {
    mocks.authorized.mockImplementation(async (_session, path: string) => path === '/api/auth/me' ? identity : identity);
    const response = await call('POST', 'users', create);expect(response.status).toBe(201);
    expect(await response.json()).toEqual(identity);
    expect(mocks.authorized).toHaveBeenLastCalledWith(expect.anything(), '/api/auth/users', { ...create, displayName: 'Test', email: 'new@example.test' });
  });
  it.each([
    null, [], {}, { ...create, extra: true }, { ...create, displayName: ' ' }, { ...create, displayName: 'x'.repeat(101) },
    { ...create, email: 5 }, { ...create, email: 'a'.repeat(255) }, { ...create, email: 'a@b' }, { ...create, email: 'a@@b.c' },
    { ...create, email: 'a@.b.c' }, { ...create, email: 'a@b.c.' }, { ...create, email: 'a b@c.d' },
    { ...create, password: 'short' }, { ...create, password: 'x'.repeat(129) }, { ...create, password: ' '.repeat(12) }, { ...create, role: 'ROOT' },
  ])('validates account creation %#', async body => { expect((await call('POST', 'users', body)).status).toBe(400); });
  it('requires an exact origin, JSON and configured origin', async () => {
    expect((await call('POST', 'users', create, { Origin: 'https://outside.test' })).status).toBe(403);
    expect((await call('POST', 'users', create, { 'Content-Type': 'text/plain' })).status).toBe(403);
    vi.stubEnv('OLIVESMART_ORIGIN', '');expect((await call('POST', 'users', create)).status).toBe(403);
  });
  it('rejects demo, non-admin and absent sessions', async () => {
    mocks.demoMode.mockReturnValue(true);expect((await call('GET', 'users')).status).toBe(403);
    mocks.demoMode.mockReturnValue(false);mocks.authorized.mockResolvedValue({ ...identity, roles: ['AGRONOMIST'] });
    expect((await call('GET', 'users')).status).toBe(403);
    mocks.requireSession.mockImplementation(() => { throw new ApiError(401); });
    const response = await call('GET', 'users');expect(response.status).toBe(401);expect(response.headers.get('set-cookie')).toContain('Max-Age=0');
  });
  it('grants only active non-admin users, preserving HTTP methods', async () => {
    mocks.authorized.mockImplementation(async (_session, path: string) => path === '/api/auth/me' ? identity : { role: 'FARMER', enabled: true });
    const path = `parcels/${parcelId}/access/${userId}`;
    expect((await call('PUT', path, {})).status).toBe(204);
    expect(mocks.authorized).toHaveBeenLastCalledWith(expect.anything(), '/api/admin/'+path, undefined, 'PUT');
    expect((await call('DELETE', path, {})).status).toBe(204);
    expect(mocks.authorized).toHaveBeenLastCalledWith(expect.anything(), '/api/admin/'+path, undefined, 'DELETE');
    for (const user of [{ enabled: false, role: 'FARMER' }, { enabled: true, role: 'ADMIN' }]) {
      mocks.authorized.mockImplementation(async (_session, p: string) => p === '/api/auth/me' ? identity : user);
      expect((await call('PUT', path, {})).status).toBe(400);
      expect((await call('DELETE', path, {})).status).toBe(204);
    }
  });
  it.each([`parcels/bad/access/${userId}`, `parcels/${parcelId}/access/bad`, `parcels/${parcelId}/access/${userId}?q=x`])('rejects malformed access target %s', async path => {
    expect((await call('PUT', path, {})).status).toBe(400);
  });
  it('rejects extra access fields, unknown routes, invalid JSON and query on creation', async () => {
    expect((await call('PUT', `parcels/${parcelId}/access/${userId}`, { role: 'ADMIN' })).status).toBe(400);
    expect((await call('POST', 'users?q=x', create)).status).toBe(400);
    expect((await call('POST', 'users')).status).toBe(400);
    expect((await call('GET', 'unknown')).status).toBe(404);
    expect((await call('POST', 'unknown', {})).status).toBe(404);
  });
  it.each([400,401,403,404,409,429,503,500])('maps upstream status %i without leaking details', async status => {
    mocks.authorized.mockRejectedValue(new ApiError(status, 'private_detail'));
    const response = await call('GET', 'users');expect(response.status).toBe(status === 500 ? 503 : status);
    expect(await response.text()).not.toContain('private_detail');
  });
  it('maps unexpected errors to service unavailable', async () => {
    mocks.authorized.mockRejectedValue(new Error('sensitive upstream message'));
    const response = await call('GET', 'users');expect(response.status).toBe(503);expect(await response.text()).not.toContain('sensitive');
  });
});
