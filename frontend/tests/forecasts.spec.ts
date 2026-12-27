import { expect, test } from '@playwright/test';

async function enter(page: import('@playwright/test').Page) {
  await page.goto('/');
  await page.getByLabel('Adresse email').fill('demo@olivesmart.test');
  await page.getByLabel('Mot de passe').fill('OliveDemo2026');
  await page.getByRole('button', { name: 'Se connecter', exact: true }).click();
  await page.locator('.parcel-list').getByRole('link', { name: /Oliveraie Al Haouz/ }).click();
  await expect(page.getByRole('heading', { name: 'Prévisions NDVI' })).toBeVisible();
}

test('calcul, historique, détail et absence de débordement', async ({ page }, info) => {
  await enter(page);
  await expect(page.getByText(/Prévisions fictives de démonstration/)).toBeVisible();
  await page.getByLabel('Mois cible').fill('2025-02');
  await page.getByRole('button', { name: 'Calculer la prévision', exact: true }).click();
  await expect(page.getByTestId('predicted-ndvi')).toHaveText('0,54');
  await page.getByText('Voir les six mois d’entrée', { exact: true }).click();
  await expect(page.locator('.forecast-details tbody tr')).toHaveCount(6);
  await expect(page.locator('.forecast-history li').first()).toBeVisible();
  await page.reload();
  await page.getByRole('button', { name: /Consulter la prévision/ }).first().click();
  await expect(page.getByTestId('predicted-ndvi')).toHaveText('0,54');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await page.screenshot({ path: `test-results/forecasts-${info.project.name}.png`, fullPage: true });
});

test('une réponse perdue conserve la même demande après rechargement', async ({ page }) => {
  await enter(page);
  await page.getByLabel('Mois cible').fill('2024-12');
  let firstId = '';
  let calls = 0;
  await page.route('**/forecasts', async route => {
    if (route.request().method() !== 'POST') return route.continue();
    const body = route.request().postDataJSON();
    calls++;
    if (calls === 1) {
      firstId = body.requestId;
      await route.fetch();
      return route.fulfill({ status: 503, json: { message: 'Réponse perdue de test.' } });
    }
    expect(body.requestId).toBe(firstId);
    return route.continue();
  });
  await page.getByRole('button', { name: 'Calculer la prévision', exact: true }).click();
  await expect(page.locator('.forecast-panel').getByRole('alert')).toContainText('Réponse perdue');
  await page.reload();
  await page.getByRole('button', { name: 'Calculer la prévision', exact: true }).click();
  await expect(page.getByTestId('predicted-ndvi')).toBeVisible();
  await expect(page.getByLabel('Mois cible')).toHaveValue('2024-12');
  expect(calls).toBe(2);
});

test('données insuffisantes et expiration de session', async ({ page, context }) => {
  await enter(page);
  await page.getByRole('link', { name: 'Toutes les parcelles' }).click();
  await page.getByRole('link', { name: /Parcelle d’Agafay/ }).click();
  await page.getByRole('button', { name: 'Calculer la prévision', exact: true }).click();
  await expect(page.locator('.forecast-panel').getByRole('alert')).toBeVisible();
  await context.clearCookies();
  await page.getByRole('button', { name: 'Calculer la prévision', exact: true }).click();
  await expect(page.getByText('Votre session a expiré. Connectez-vous de nouveau.', { exact: true })).toBeVisible();
});
