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

test('espace admin : droits, profil persistant et changement de mot de passe', async ({ page, request }) => {
  const credentials = { email: 'gateway@olivesmart.test', password: 'PretendPassword' };
  await request.post(`${endpoint}/login`, { headers: { Origin: origin }, data: credentials });
  expect((await request.post(`${endpoint}/account/profile`, { headers: { Origin: origin }, data: { displayName: 'Forbidden' } })).status()).toBe(403);
  await request.post(`${endpoint}/logout`, { headers: { Origin: origin }, data: {} });
  await page.goto('/?view=admin');
  await page.getByLabel('Adresse email').fill('admin@olivesmart.test');
  await page.getByLabel('Mot de passe', { exact: true }).fill('PretendAdminPassword');
  await page.getByRole('button', { name: 'Se connecter', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Votre espace administrateur' })).toBeVisible();
  await page.getByRole('button', { name: 'Mon compte', exact: true }).click();
  expect((await page.request.post(`${endpoint}/account/profile`, { headers: { Origin: 'https://outside.test' }, data: { displayName: 'No' } })).status()).toBe(403);
  expect((await page.request.post(`${endpoint}/account/profile`, { headers: { Origin: origin }, data: { displayName: 'No', role: 'ADMIN' } })).status()).toBe(400);
  await page.getByLabel('Nom d’utilisateur affiché').fill('Yassine validation');
  await page.getByRole('button', { name: 'Enregistrer le nom' }).click();
  await expect(page.getByRole('status')).toHaveText('Votre nom d’utilisateur a été enregistré.');
  await expect(page.locator('.sidebar-account')).toContainText('Yassine validation');
  await page.reload();
  await page.getByRole('button', { name: 'Mon compte', exact: true }).click();
  await expect(page.getByLabel('Nom d’utilisateur affiché')).toHaveValue('Yassine validation');
  await page.getByLabel('Mot de passe actuel', { exact: true }).fill('wrong-password');
  await page.getByLabel('Nouveau mot de passe', { exact: true }).fill('UpdatedAdminPassword2026');
  await page.getByLabel('Confirmer le nouveau mot de passe').fill('DifferentPassword2026');
  await page.getByRole('button', { name: 'Modifier le mot de passe' }).click();
  await expect(page.locator('.account-alert')).toContainText('ne correspondent pas');
  await page.getByLabel('Confirmer le nouveau mot de passe').fill('UpdatedAdminPassword2026');
  await page.getByRole('button', { name: 'Modifier le mot de passe' }).click();
  await expect(page.locator('.account-alert')).toHaveText('Le mot de passe actuel est incorrect.');
  await page.getByLabel('Mot de passe actuel', { exact: true }).fill('PretendAdminPassword');
  await page.getByRole('button', { name: 'Modifier le mot de passe' }).click();
  await expect(page.getByRole('heading', { name: 'Connexion' })).toBeVisible();
  expect((await page.request.get(`${endpoint}/session`)).status()).toBe(401);
  await page.getByLabel('Adresse email').fill('admin@olivesmart.test');
  await page.getByLabel('Mot de passe', { exact: true }).fill('PretendAdminPassword');
  await page.getByRole('button', { name: 'Se connecter', exact: true }).click();
  await expect(page.locator('.login-card [role="alert"]')).toHaveText('Email ou mot de passe incorrect.');
  await page.getByLabel('Mot de passe', { exact: true }).fill('UpdatedAdminPassword2026');
  await page.getByRole('button', { name: 'Se connecter', exact: true }).click();
  await page.getByRole('button', { name: 'Mon compte', exact: true }).click();
  await expect(page.getByLabel('Nom d’utilisateur affiché')).toHaveValue('Yassine validation');
});
