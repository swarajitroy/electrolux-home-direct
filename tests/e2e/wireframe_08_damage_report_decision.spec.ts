import { expect, test } from './_pipeline_guard';

// 1x1 transparent PNG
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==', 'base64');

test('customer reports damage with a photo and sees a decision without remedy controls', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Email address').fill('daniel@homedirect.test');
  await page.getByLabel('Password').fill('HomeDirect!2026');
  await page.getByRole('main').getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('banner').getByText('Signed in')).toBeVisible();

  await page.getByRole('contentinfo').getByRole('link', { name: 'Order status' }).click();
  await page.getByRole('link', { name: 'HD-SAMPLE-0002' }).click();
  await page.getByRole('link', { name: 'Report damage' }).click();

  await expect(page.getByRole('heading', { name: 'Report damage to a delivered item' })).toBeVisible();
  await expect(page.getByText('Not sent yet')).toBeVisible();
  await page.getByLabel('Photo files').setInputFiles({ name: 'dent.png', mimeType: 'image/png', buffer: PNG });
  await expect(page.locator('.od-chip', { hasText: 'Uploaded' })).toBeVisible();
  await page.getByRole('button', { name: 'Submit damage report' }).click();

  await expect(page.locator('.od-chip', { hasText: 'Report received' })).toBeVisible();
  const received = page.locator('section#received');
  await expect(received.getByText(/^HD-CASE-/).first()).toBeVisible();
  await expect(received.getByText('1 photo')).toBeVisible();

  await page.getByRole('button', { name: 'See the decision' }).click();
  await expect(page.getByText('Your report is eligible for a remedy')).toBeVisible();
  await expect(page.getByText('This is a decision only. Nothing has been arranged or confirmed.')).toBeVisible();
  await expect(page.getByText(/Rule version \S+/)).toBeVisible();
  await page.getByText('How we decided').click();
  await expect(page.getByText(/What rule we applied/)).toBeVisible();

  await expect(page.getByRole('button', { name: /remedy|schedul|confirm|arrange/i })).toHaveCount(0);
  await expect(page.getByRole('link', { name: /remedy|schedul|arrange/i })).toHaveCount(0);
});
