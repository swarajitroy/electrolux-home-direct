import { expect, test } from './_pipeline_guard';
import { loginAndReachFitCheck } from './support/flow';

test('daniel approves the sandbox card and lands on the order', async ({ page }) => {
  await loginAndReachFitCheck(page);
  await page.getByLabel('Width of the cut-out, in millimetres').fill('600');
  await page.getByLabel('Height of the cut-out, in millimetres').fill('850');
  await page.getByLabel('Depth of the cut-out, in millimetres').fill('600');
  await page.getByRole('radio', { name: /Hinges on the left/ }).check();
  await page.getByLabel('Free space around the appliance for air, in millimetres').fill('50');
  await page.getByLabel('Narrowest doorway width, in millimetres').fill('760');
  await page.getByRole('button', { name: 'Check fit' }).click();
  await expect(page.getByRole('region', { name: 'Fit result' })).toBeVisible();
  await page.getByRole('checkbox', { name: /Installation/ }).check();
  await page.getByRole('button', { name: 'Review your order' }).click();
  await expect(page.getByRole('heading', { name: 'Review and pay' })).toBeVisible();

  const summary = page.getByRole('complementary', { name: 'Your order' });
  await expect(summary.getByText('Total')).toBeVisible();
  await expect(page.getByText('Your window is held for you')).toBeVisible();
  await summary.getByRole('button', { name: 'Why this fee' }).click();
  await expect(page.getByRole('dialog')).toContainText('Rule name and version');
  await page.getByRole('button', { name: 'Close fee explanation' }).click();

  // Provider-hosted card fields: the sandbox approve test card, entered inside the iframe only.
  const frame = page.frameLocator('iframe[title="Payment provider card fields"]');
  await frame.getByLabel('Card number').fill('4242424242424242');
  await frame.getByRole('button', { name: 'Use this card' }).click();
  await expect(page.getByText('Card details received by the payment provider.')).toBeVisible();

  const visited: string[] = [];
  page.on('framenavigated', (f) => visited.push(new URL(f.url()).pathname));
  const orderResponse = page.waitForResponse((r) => r.url().endsWith('/orders') && r.request().method() === 'POST');
  await page.getByRole('button', { name: 'Pay and place order' }).click();
  const created = await orderResponse;
  expect(created.status()).toBe(201);
  const order = (await created.json()) as { id: string; reference: string };
  expect(order.reference).toMatch(/^HD-/);
  await expect.poll(() => visited.some((p) => p === `/orders/${order.id}`)).toBe(true);
});
