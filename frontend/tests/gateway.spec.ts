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


test('prévisions : renouvellement POST, validation et erreurs sans fuite amont', async ({ request }) => {
  await request.post(`${endpoint}/login`, { headers: { Origin: origin },
    data: { email: 'gateway@olivesmart.test', password: 'PretendPassword' } });
  const path = `${endpoint}/parcels/${parcel}/forecasts`;
  const body = { requestId: '88888888-8888-4888-8888-888888888888', targetMonth: '2025-02' };
  expect((await request.post(path, { headers: { Origin: 'https://example.test' }, data: body })).status()).toBe(403);
  expect((await request.post(path, { headers: { Origin: origin }, data: { ...body, injected: true } })).status()).toBe(400);
  expect((await request.get(path + '?size=101')).status()).toBe(400);
  const result = await request.post(path, { headers: { Origin: origin }, data: body });
  expect(result.status()).toBe(200);
  expect(await result.json()).toMatchObject(body);
  expect(await (await request.get('http://127.0.0.1:3102')).json()).toMatchObject({ refreshCalls: 1 });
  for (const [month, status] of [['2001-01', 422], ['2001-02', 502], ['2001-03', 504]] as const) {
    const failure = await request.post(path, { headers: { Origin: origin }, data: { ...body, targetMonth: month } });
    expect(failure.status()).toBe(status);
    expect(await failure.text()).not.toMatch(/secret upstream|accessToken|refreshToken/);
  }
  await request.post(`${endpoint}/logout`, { headers: { Origin: origin }, data: {} });
});
