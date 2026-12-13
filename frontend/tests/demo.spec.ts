import { expect, test, type Page } from '@playwright/test';
import { mkdir } from 'node:fs/promises';

async function waitForMapTiles(page: Page) {
  // A screenshot can still show parcel polygons when the external tile server is unavailable.
  await page.locator('.leaflet-tile-loaded').first().waitFor({ timeout: 4000 }).catch(() => undefined);
}

async function signIn(page: Page, email = 'demo@olivesmart.test') {
  await page.goto('/');
  await page.getByLabel('Adresse email').fill(email);
  await page.getByLabel('Mot de passe').fill('OliveDemo2026');
  await page.getByRole('button', { name: 'Se connecter', exact: true }).click();
}

test('connexion, tableau de bord, années NDVI et déconnexion', async ({ page }, info) => {
  await page.goto('/');
  const screenshots = process.env.OLIVESMART_SCREENSHOTS === '1';
  const prefix = `docs/screenshots/${info.project.name}`;
  if (screenshots) {
    await mkdir('docs/screenshots', { recursive: true });
    if (info.project.name === 'bureau') {
      await expect(page.getByRole('heading', { name: 'Connexion' })).toBeVisible();
      await page.screenshot({ path: `${prefix}-connexion.png`, fullPage: true });
    }
  }

  await signIn(page);
  await expect(page.getByText('Soufiane Démo')).toBeVisible();
  await expect(page.getByText('Exploitant')).toBeVisible();
  await expect(page.getByText('Démonstration · Données simulées')).toBeVisible();
  await expect(page.locator('.leaflet-overlay-pane path')).toHaveCount(3);
  await expect(page.getByRole('link', { name: /Oliveraie Al Haouz/ })).toBeVisible();
  if (screenshots && info.project.name === 'bureau') {
    await waitForMapTiles(page);
    await page.screenshot({ path: `${prefix}-parcelles.png`, fullPage: true });
  }
  await page.getByRole('link', { name: /Oliveraie Al Haouz/ }).click();
  await expect(page.getByRole('heading', { name: 'Oliveraie Al Haouz' })).toBeVisible();
  await expect(page.getByLabel('Année')).toHaveValue('2025');
  await expect(page.getByLabel('Courbe NDVI mensuelle pour 2025')).toBeVisible();
  if (screenshots) {
    await waitForMapTiles(page);
    await page.screenshot({ path: `${prefix}-historique.png`, fullPage: true });
  }
  await page.getByText('Voir les observations mensuelles').click();
  await expect(page.getByRole('row', { name: 'Mai Sans mesure' })).toBeVisible();
  await expect(page.getByRole('row', { name: 'Juin Sans mesure' })).toBeVisible();
  await page.getByLabel('Année').selectOption('2024');
  await expect(page.getByLabel('Courbe NDVI mensuelle pour 2024')).toBeVisible();
  await page.getByText('Voir les observations mensuelles').click();
  await expect(page.getByRole('row', { name: 'Mai 0,68' })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBeTruthy();
  await page.getByRole('button', { name: 'Se déconnecter' }).click();
  await expect(page.getByRole('heading', { name: 'Connexion' })).toBeVisible();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Connexion' })).toBeVisible();
});

test('un contour sur la carte ouvre la fiche de sa parcelle', async ({ page }) => {
  await signIn(page);
  await page.locator('.leaflet-overlay-pane path').first().click();
  await expect(page.getByRole('heading', { name: 'Oliveraie Al Haouz' })).toBeVisible();
});

test('identifiants incorrects et liste vide', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Adresse email').fill('vide@olivesmart.test');
  await page.getByLabel('Mot de passe').fill('incorrect');
  await page.getByRole('button', { name: 'Se connecter', exact: true }).click();
  await expect(page.getByText('Email ou mot de passe incorrect.', { exact: true })).toBeVisible();
  await signIn(page, 'vide@olivesmart.test');
  await expect(page.getByText('Aucune parcelle accessible pour ce compte.')).toBeVisible();
  await page.goto('/parcelles/11111111-1111-4111-8111-111111111111');
  await expect(page.getByText('Cette parcelle est introuvable ou inaccessible.', { exact: true })).toBeVisible();
});

test('parcelle sans historique, année vide et session expirée', async ({ page, context }) => {
  await signIn(page);
  await page.getByRole('link', { name: /Parcelle d’Agafay/ }).click();
  await expect(page.getByText('Aucune observation NDVI disponible pour cette parcelle.')).toBeVisible();
  await page.getByRole('link', { name: 'Toutes les parcelles' }).click();
  await page.getByRole('link', { name: /Oliveraie Al Haouz/ }).click();
  await expect(page.getByLabel('Courbe NDVI mensuelle pour 2025')).toBeVisible();

  await page.route('**/observations?year=2024', async (route) => {
    const parcelId = '11111111-1111-4111-8111-111111111111';
    await route.fulfill({ json: { parcelId, year: 2024, items: [], validCount: 0 } });
  });
  await page.getByLabel('Année').selectOption('2024');
  await expect(page.getByText('Aucune observation NDVI disponible pour 2024.')).toBeVisible();
  await context.clearCookies();
  await page.getByLabel('Année').selectOption('2025');
  await expect(page.getByText('Votre session a expiré. Connectez-vous de nouveau.', { exact: true })).toBeVisible();
});
