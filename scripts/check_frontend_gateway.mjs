// Opt-in smoke test against the local Docker frontend. No imports or account creation.
import { createRequire } from 'node:module';
import { setTimeout as delay } from 'node:timers/promises';

const { chromium } = createRequire(new URL('../frontend/package.json', import.meta.url))('@playwright/test');
const origin = 'http://127.0.0.1:3000';
const api = origin + '/api/olivesmart';
const { RECIPE_EMAIL: email, RECIPE_PASSWORD: password, RECIPE_ROLE: role } = process.env;
delete process.env.RECIPE_PASSWORD;
delete process.env.RECIPE_EMAIL;
if (!email || !password || !['ADMIN', 'FARMER', 'AGRONOMIST'].includes(role)) {
  throw new Error('Set RECIPE_EMAIL, RECIPE_PASSWORD and RECIPE_ROLE for a local test account.');
}

function check(ok, message) {
  if (!ok) throw new Error(message);
}

const browser = await chromium.launch({ channel: 'chrome' });
try {
  const context = await browser.newContext();
  const page = await context.newPage();
  const get = async (path, status = 200) => {
    const response = await context.request.get(api + path, { maxRedirects: 0 });
    check(response.status() === status, path + ' HTTP ' + response.status());
    const data = await response.json();
    check(!/accessToken|refreshToken|eyJ[\w-]+\./.test(JSON.stringify(data)), 'Token exposed by BFF');
    return data;
  };

  await page.goto(origin, { waitUntil: 'domcontentloaded' });
  await get('/session', 401);
  await page.getByLabel('Adresse email').fill(email);
  await page.getByLabel('Mot de passe').fill(password);
  const login = page.waitForResponse(r => r.url() === api + '/login');
  await page.getByRole('button', { name: 'Se connecter', exact: true }).click();
  const response = await login;
  check(response.status() === 200, 'Login HTTP ' + response.status());
  const viewer = await response.json();
  check(viewer.demo === false && viewer.identity.roles.includes(role), 'Unexpected mode or role');
  check(!/accessToken|refreshToken|eyJ[\w-]+\./.test(JSON.stringify(viewer)), 'Token in login response');
  const cookie = (await context.cookies()).find(c => c.name === 'olivesmart_session');
  check(cookie?.httpOnly && cookie.sameSite === 'Lax', 'Missing or invalid session cookie');
  await page.reload({ waitUntil: 'domcontentloaded' });
  await page.getByRole('button', { name: 'Se déconnecter' }).waitFor();
  check((await get('/session')).identity.id === viewer.identity.id, 'Session lost on reload');
  check(await page.evaluate(() => !/accessToken|refreshToken|eyJ[\w-]+\./i.test(
    JSON.stringify([localStorage, sessionStorage, document.cookie]))), 'Token in browser storage');
  const parcels = await get('/parcels?page=0&size=20');
  check(Array.isArray(parcels.items), 'Invalid parcel page');
  console.log('Real session OK, visible parcels:', parcels.totalElements);

  if (process.argv.includes('--wait-expiry')) {
    // Default access lifetime (15 minutes) plus clock tolerance and margin.
    await delay(975_000);
    await Promise.all(Array.from({ length: 4 }, () => get('/parcels')));
    console.log('Four concurrent reads after expiry OK');
  }

  const logout = page.waitForResponse(r => r.url() === api + '/logout');
  await page.getByRole('button', { name: 'Se déconnecter' }).click();
  check((await logout).status() === 204, 'Logout failed');
  await get('/session', 401);
  console.log('Logout and anonymous rejection OK');
} finally {
  await browser.close();
}
