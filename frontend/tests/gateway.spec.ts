import { expect, test } from '@playwright/test';

const origin = 'http://127.0.0.1:3101';
const endpoint = '/api/olivesmart';
const parcel = '11111111-1111-4111-8111-111111111111';

test('le BFF sérialise le renouvellement et applique les limites de session', async ({ request }) => {
  const credentials = { email: 'gateway@olivesmart.test', password: 'PretendPassword' };
  const forbidden = await request.post(`${endpoint}/login`, {
    headers: { Origin: 'https://example.test' }, data: credentials,
  });
  expect(forbidden.status()).toBe(403);

  const login = await request.post(`${endpoint}/login`, { headers: { Origin: origin }, data: credentials });
  expect(login.status()).toBe(200);
  expect(login.headers()['set-cookie']).toContain('HttpOnly');
  expect(await login.json()).toEqual({
    demo: false, identity: expect.objectContaining({ displayName: 'Compte de test gateway' }),
  });

  const results = await Promise.all(Array.from({ length: 4 }, () => request.get(`${endpoint}/parcels`)));
  expect(results.map((result) => result.status())).toEqual([200, 200, 200, 200]);
  const stub = 'http://127.0.0.1:3102';
  expect(await (await request.get(stub)).json()).toMatchObject({ refreshCalls: 1 });

  const unauthorized = await request.get(`${endpoint}/parcels/${parcel}`);
  expect(unauthorized.status()).toBe(403);
  expect(await unauthorized.json()).toMatchObject({ message: 'Vous n’avez pas accès à cette ressource.' });
  expect((await request.get(`${endpoint}/parcels/${parcel}/observations?year=2025`)).status()).toBe(503);
  expect((await request.post(`${endpoint}/logout`, { headers: { Origin: origin }, data: {} })).status()).toBe(204);
  expect(await (await request.get(stub)).json()).toEqual({ refreshCalls: 1, revoked: true });
  expect((await request.get(`${endpoint}/session`)).status()).toBe(401);
});
