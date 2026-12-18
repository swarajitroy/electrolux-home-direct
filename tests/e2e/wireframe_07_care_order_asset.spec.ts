import { expect, test } from './_pipeline_guard';

test('care agent reads order, evidence, payment and asset records from the backend', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Email address').fill('sara.care@homedirect.test');
  await page.getByLabel('Password').fill('HomeDirect!2026');
  await page.getByRole('main').getByRole('button', { name: 'Sign in' }).click();
  await expect(page).toHaveURL(/\/care$/);

  await page.getByRole('link', { name: 'HD-SAMPLE-0002' }).click();
  await expect(page.getByRole('heading', { name: 'Order HD-SAMPLE-0002' })).toBeVisible();
  await expect(page.getByText('Read-only record.')).toBeVisible();
  await expect(page.getByText('Context from the customer')).toBeVisible();

  const summary = page.locator('section[aria-labelledby="order-h"]');
  await expect(summary.getByText('Order ID')).toBeVisible();
  await expect(summary.getByText('Delivered', { exact: true }).first()).toBeVisible();
  await expect(summary.getByText('Total paid and due')).toBeVisible();

  const evidence = page.getByRole('table', { name: 'Dispatch and evidence status' });
  await expect(evidence.getByRole('rowheader', { name: 'Dispatch serial scan' })).toBeVisible();
  await expect(evidence.getByRole('rowheader', { name: 'Photos' })).toBeVisible();
  await expect(evidence.getByRole('rowheader', { name: 'Customer signature' })).toBeVisible();
  await expect(evidence.getByRole('rowheader', { name: 'Haul-away' })).toBeVisible();
  await expect(evidence.getByText('Old unit collected')).toBeVisible();
  await expect(evidence.getByRole('rowheader', { name: 'Serial check' })).toHaveCount(0);

  const payment = page.locator('section[aria-labelledby="payment-h"]');
  await expect(payment.locator('.cw-chip', { hasText: 'Paid' })).toBeVisible();

  const asset = page.locator('section[aria-labelledby="asset-h"]');
  await expect(asset.locator('.cw-chip', { hasText: 'Registered' })).toBeVisible();
  await expect(asset.getByText('SAMPLE-SN-4402')).toBeVisible();
  await expect(asset.getByText('Home Direct order')).toBeVisible();

  // The record is read-only: no capture, refund or edit control anywhere on the page.
  await expect(page.getByRole('button', { name: /capture|refund|edit|override/i })).toHaveCount(0);
});
