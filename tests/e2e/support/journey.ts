import { expect, type Locator, type Page } from '../_pipeline_guard';
import { loginAndReachFitCheck } from './flow';

// 1x1 PNG accepted by the evidence upload.
export const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64');
export const PASSWORD = 'HomeDirect!2026';

export async function signIn(page: Page, email: string): Promise<void> {
  await page.goto('/login');
  await page.getByLabel('Email address').fill(email);
  await page.getByLabel('Password').fill(PASSWORD);
  await page.getByRole('main').getByRole('button', { name: 'Sign in' }).click();
}

/** daniel: postcode -> offer -> window -> fit check -> review and pay page. */
export async function reachCheckout(page: Page): Promise<Locator> {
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
  return page.getByRole('complementary', { name: 'Your order' });
}

export async function enterCard(page: Page, number: string): Promise<void> {
  const frame = page.frameLocator('iframe[title="Payment provider card fields"]');
  await frame.getByLabel('Card number').fill(number);
  await frame.getByRole('button', { name: 'Use this card' }).click();
  await expect(page.getByText('Card details received by the payment provider.')).toBeVisible();
}

export async function drawSignature(page: Page): Promise<void> {
  const canvas = page.getByLabel('Signature drawing surface');
  await canvas.scrollIntoViewIfNeeded();
  const box = await canvas.boundingBox();
  if (!box) throw new Error('signature canvas has no box');
  await page.mouse.move(box.x + 30, box.y + 40);
  await page.mouse.down();
  await page.mouse.move(box.x + 120, box.y + 90, { steps: 5 });
  await page.mouse.move(box.x + 200, box.y + 50, { steps: 5 });
  await page.mouse.up();
}
