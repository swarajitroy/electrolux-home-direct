import { expect, test } from './_pipeline_guard';

test('customer opens a delivered order and sees delivery, collection, registration and the report link', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Email address').fill('daniel@homedirect.test');
  await page.getByLabel('Password').fill('HomeDirect!2026');
  await page.getByRole('main').getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('banner').getByText('Signed in')).toBeVisible();

  await page.getByRole('contentinfo').getByRole('link', { name: 'Order status' }).click();
  await expect(page.getByRole('heading', { name: 'Your orders' })).toBeVisible();
  await page.getByRole('link', { name: 'HD-SAMPLE-0002' }).click();

  await expect(page.getByRole('heading', { name: 'Your order is placed' })).toBeVisible();
  await expect(page.locator('.sh-ref', { hasText: 'HD-SAMPLE-0002' }).first()).toBeVisible();
  const after = page.locator('section[aria-labelledby="del-h"]');
  await expect(after.locator('.od-chip', { hasText: 'Delivered' })).toBeVisible();
  await expect(after.locator('.od-chip', { hasText: 'Old unit collected' })).toBeVisible();
  await expect(after.getByText('serial SAMPLE-SN-4402')).toBeVisible();
  await expect(after.getByText(/Welcome to My Appliances/)).toBeVisible();
  await expect(page.getByRole('link', { name: 'Report damage' })).toBeVisible();
  await expect(page.getByText(/certificate/i)).toHaveCount(0);
});
