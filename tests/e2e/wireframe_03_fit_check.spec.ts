import { expect, test } from './_pipeline_guard';
import { loginAndReachFitCheck } from './support/flow';

const TITLES: Record<string, string> = {
  fits: 'It should fit',
  fits_with_kit: 'It should fit with an install kit',
  does_not_fit: 'It may not fit this space',
};

test('daniel checks the fit and proceeds to checkout', async ({ page }) => {
  await loginAndReachFitCheck(page);
  await expect(page.getByRole('heading', { name: 'Check that it fits' })).toBeVisible();
  await expect(page.getByText(/You are signed in\. Your postcode and chosen window are kept/)).toBeVisible();

  // Validation state first: nothing is sent while fields are missing.
  await page.getByRole('button', { name: 'Check fit' }).click();
  await expect(page.getByRole('alert').filter({ hasText: 'There is a problem' })).toContainText('things need fixing');
  await expect(page.getByText('Error: Door swing: choose the side the door hinges on.')).toBeVisible();

  await page.getByLabel('Width of the cut-out, in millimetres').fill('600');
  await page.getByLabel('Height of the cut-out, in millimetres').fill('850');
  await page.getByLabel('Depth of the cut-out, in millimetres').fill('600');
  await page.getByRole('radio', { name: /Hinges on the left/ }).check();
  await page.getByLabel('Free space around the appliance for air, in millimetres').fill('50');
  await page.getByLabel('Narrowest doorway width, in millimetres').fill('760');

  const [response] = await Promise.all([
    page.waitForResponse((r) => r.url().endsWith('/fit-checks') && r.request().method() === 'POST'),
    page.getByRole('button', { name: 'Check fit' }).click(),
  ]);
  expect(response.status()).toBe(201);
  const body = (await response.json()) as { result: string };
  expect(Object.keys(TITLES)).toContain(body.result);
  await expect(page.getByRole('region', { name: 'Fit result' })).toContainText(TITLES[body.result]);
  await expect(page.getByText(/Your fit result is saved with this order line/)).toBeVisible();

  await page.getByRole('checkbox', { name: /Installation/ }).check();
  await page.getByRole('button', { name: 'Review your order' }).click();
  await expect(page).toHaveURL(/\/checkout$/);
  await expect(page.getByRole('heading', { name: 'Review and pay' })).toBeVisible();
});
