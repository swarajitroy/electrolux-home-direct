import { expect, test, type Page } from './_pipeline_guard';
import { PNG, signIn } from './support/journey';

async function reportAsDaniel(page: Page, reference: string, photo = true) {
  await page.getByRole('contentinfo').getByRole('link', { name: 'Order status' }).click();
  await page.getByRole('link', { name: reference }).click();
  await page.getByRole('link', { name: 'Report damage' }).click();
  await expect(page.getByRole('heading', { name: 'Report damage to a delivered item' })).toBeVisible();
  if (photo) {
    await page.getByLabel('Photo files').setInputFiles({ name: 'dent.png', mimeType: 'image/png', buffer: PNG });
    await expect(page.locator('.od-chip', { hasText: 'Uploaded' })).toBeVisible();
  }
  await page.getByRole('button', { name: 'Submit damage report' }).click();
  await expect(page.locator('.od-chip', { hasText: 'Report received' })).toBeVisible();
  await page.getByRole('button', { name: 'See the decision' }).click();
}

async function noRemedyControl(page: Page) {
  await expect(page.getByRole('button', { name: /remedy|schedul|confirm|arrange/i })).toHaveCount(0);
  await expect(page.getByRole('link', { name: /remedy|schedul|arrange/i })).toHaveCount(0);
}

test('damage report: eligible and not eligible outcomes, care sees the same outcome without a remedy control', async ({ browser }) => {
  const shopper = await (await browser.newContext()).newPage();
  await signIn(shopper, 'daniel@homedirect.test');
  await expect(shopper.getByRole('banner').getByText('Signed in')).toBeVisible();

  await reportAsDaniel(shopper, 'HD-SAMPLE-0002');
  await expect(shopper.getByText('Your report is eligible for a remedy')).toBeVisible();
  await expect(shopper.getByText(/Rule version \S+/)).toBeVisible();
  await expect(shopper.getByText('This is a decision only. Nothing has been arranged or confirmed.')).toBeVisible();
  await noRemedyControl(shopper);
  const caseRef = (await shopper.locator('section#received').getByText(/^HD-CASE-/).first().innerText()).trim();

  await shopper.goto('/orders');
  await reportAsDaniel(shopper, 'HD-SAMPLE-0003');
  await expect(shopper.getByText('Your report is not eligible for a remedy')).toBeVisible();
  await noRemedyControl(shopper);

  // sara.care opens the case view and sees the same outcome, with no remedy control.
  const care = await (await browser.newContext()).newPage();
  await signIn(care, 'sara.care@homedirect.test');
  await expect(care).toHaveURL(/\/care$/);
  await care.getByRole('link', { name: 'HD-SAMPLE-0002' }).click();
  await care.getByRole('navigation', { name: 'Record sections' }).getByRole('link', { name: 'Damage case' }).click();
  await expect(care.getByRole('heading', { name: /^Case HD-CASE-/ })).toBeVisible();
  await expect(care.getByText('This decision is information only. No remedy can be started from this screen.')).toBeVisible();
  await care.getByRole('button', { name: 'Check the decision' }).click();
  await expect(care.getByText('Your report is eligible for a remedy')).toBeVisible();
  await expect(care.getByText(/not eligible/i)).toHaveCount(0);
  await noRemedyControl(care);
  expect(caseRef).toMatch(/^HD-CASE-/);
});

test('care takes a report on behalf of the customer when the photo upload fails', async ({ page, apiGuard }) => {
  apiGuard.allow(500, '/evidence/uploads');
  await signIn(page, 'sara.care@homedirect.test');
  await expect(page).toHaveURL(/\/care$/);
  await page.route('**/api/v1/evidence/uploads', (route) => route.fulfill({ status: 500, body: '{"detail":"INTERNAL_ERROR"}' }));
  await page.getByRole('link', { name: 'HD-SAMPLE-0002' }).click();
  const orderId = page.url().split('/').pop();
  await page.goto(`/orders/${orderId}/report-damage`);
  await expect(page.getByRole('heading', { name: 'Report damage to a delivered item' })).toBeVisible();
  await page.getByLabel('Photo files').setInputFiles({ name: 'dent.png', mimeType: 'image/png', buffer: PNG });
  await expect(page.getByText('Your photos did not upload').first()).toBeVisible();
  await expect(page.getByRole('link', { name: 'Ask our team to help' })).toBeVisible();
  await page.locator('.od-chip', { hasText: 'Failed' }).waitFor();
  await page.getByRole('button', { name: 'Remove photo 1' }).click();
  await page.getByRole('button', { name: 'Submit damage report' }).click();
  await expect(page.locator('.od-chip', { hasText: 'Report received' })).toBeVisible();
  await expect(page.locator('section#received').getByText(/^HD-CASE-/).first()).toBeVisible();
  await page.getByRole('button', { name: /decision/ }).first().click();
  await expect(page.getByText('Your report is eligible for a remedy')).toBeVisible();
  await noRemedyControl(page);
});
