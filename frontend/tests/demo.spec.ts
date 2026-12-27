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
  // The click can finish before the login response mounts the authenticated shell.
  await expect(page.getByRole('banner')).toBeVisible();
}

async function openMobileMenu(page: Page, isMobile: boolean) {
  if (!isMobile) return;
  const toggle = page.getByRole('button', { name: 'Ouvrir le menu', exact: true });
  await expect(toggle).toBeVisible();
  await toggle.click();
  await expect(page.getByRole('button', { name: 'Fermer le menu', exact: true })).toHaveAttribute('aria-expanded', 'true');
  await expect(page.getByRole('navigation', { name: 'Navigation principale' })).toBeVisible();
}

test('connexion, tableau de bord, années NDVI et déconnexion', async ({ page, isMobile }, info) => {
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
  await openMobileMenu(page, isMobile);
  await expect(page.getByText('Soufiane Démo')).toBeVisible();
  await expect(page.getByText('Exploitant')).toBeVisible();
  const closeMenu = page.getByRole('button', { name: 'Fermer la navigation' });
  if (isMobile) {
    await closeMenu.click();
    await expect(page.getByRole('button', { name: 'Ouvrir le menu', exact: true })).toHaveAttribute('aria-expanded', 'false');
  }
  await expect(page.getByText('Démonstration · Données simulées')).toBeVisible();
  await expect(page.locator('.leaflet-overlay-pane path')).toHaveCount(3);
  await expect(page.locator('.parcel-list').getByRole('link', { name: /Oliveraie Al Haouz/ })).toBeVisible();
  if (screenshots && info.project.name === 'bureau') {
    await waitForMapTiles(page);
    await page.screenshot({ path: `${prefix}-parcelles.png`, fullPage: true });
  }
  await page.locator('.parcel-list').getByRole('link', { name: /Oliveraie Al Haouz/ }).click();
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
  await openMobileMenu(page, isMobile);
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
  await page.locator('.parcel-list').getByRole('link', { name: /Oliveraie Al Haouz/ }).click();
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

test('recherche, sélection cartographique, calendrier et export des données', async ({ page, isMobile }, info) => {
  await signIn(page);
  const list = page.locator('.parcel-list');
  await expect(list.getByRole('link', { name: /Oliveraie Al Haouz/ })).toBeVisible();
  await page.getByRole('button', { name: 'Localiser Oliveraie Al Haouz sur la carte' }).click();
  await expect(page.getByRole('button', { name: 'Localiser Oliveraie Al Haouz sur la carte' })).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('.leaflet-overlay-pane path[fill="#dfba5b"]')).toHaveCount(1);
  await page.getByRole('textbox', { name: 'Rechercher sur cette page' }).fill('Tameslohte');
  await expect(list.getByRole('link')).toHaveCount(1);
  await expect(list.getByRole('link')).toContainText('Verger de Tameslohte');
  await page.getByRole('textbox', { name: 'Rechercher sur cette page' }).clear();
  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Exporter cette page' }).click();
  expect((await download).suggestedFilename()).toBe('olivesmart-parcelles-page.csv');
  async function navigate(label: string) {
    await openMobileMenu(page, isMobile);
    await page.getByRole('navigation', { name: 'Navigation principale' }).getByRole('button', { name: label, exact: true }).click();
  }
  await navigate('Calendrier satellite');
  await expect(page.getByRole('heading', { name: 'Observations disponibles' })).toBeVisible();
  await expect(page.locator('.calendar-list > div').first().locator('.has-observation')).toHaveCount(10);
  await navigate('Analyses');
  await expect(page.getByRole('heading', { name: 'Variations mensuelles du NDVI' })).toBeVisible();
  await navigate('Mes parcelles');
  await expect(list).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await page.screenshot({ path: `test-results/redesign-${info.project.name}.png`, fullPage: true });
});
