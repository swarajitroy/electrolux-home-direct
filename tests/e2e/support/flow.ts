import { expect, type Page } from '../_pipeline_guard';

export async function loginAndReachFitCheck(page: Page) {
  await page.goto('/login');
  await page.getByLabel('Email address').fill('daniel@homedirect.test');
  await page.getByLabel('Password').fill('HomeDirect!2026');
  await page.getByRole('main').getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('banner').getByText('Signed in')).toBeVisible();
  await page.getByLabel('Delivery postcode').fill('HD1 1AA');
  await page.getByRole('button', { name: 'Check delivery' }).click();
  await page.getByRole('button', { name: 'Choose delivery window for 8 kg washing machine' }).click();
  await page.getByRole('radio', { name: /to/ }).first().check();
  await page.getByRole('button', { name: 'Continue to fit and add-ons' }).click();
  await expect(page).toHaveURL(/\/fit-check$/);
}
