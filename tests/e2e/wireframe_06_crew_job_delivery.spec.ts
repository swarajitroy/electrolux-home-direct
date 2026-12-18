import { expect, test, type Page } from './_pipeline_guard';

// 1x1 PNG, accepted by the evidence upload (type is checked from the declared media type).
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', 'base64');

async function loginAsCrew(page: Page) {
  await page.goto('/login');
  await page.getByLabel('Email address').fill('crew.lead@homedirect.test');
  await page.getByLabel('Password').fill('HomeDirect!2026');
  await page.getByRole('main').getByRole('button', { name: 'Sign in' }).click();
  await expect(page).toHaveURL(/\/crew\/jobs$/);
}

test('crew scans the serial, adds evidence and the backend records the delivery', async ({ page }) => {
  await loginAsCrew(page);
  await page.getByRole('link', { name: 'Open job HD-SAMPLE-0001' }).click();

  await expect(page.getByRole('heading', { name: 'Your job: deliver, install and collect' })).toBeVisible();
  await expect(page.getByText('Job reference: HD-SAMPLE-0001')).toBeVisible();
  await expect(page.getByText('One action at a time. The next action is the dispatch scan.')).toBeVisible();
  await expect(page.getByText('Ready for the crew')).toBeVisible();
  await expect(page.getByRole('button', { name: /capture/i })).toHaveCount(0);

  await page.getByLabel('Serial number of the appliance').fill('SAMPLE-SN-4471');
  await page.getByRole('button', { name: 'Scan serial number' }).click();
  await expect(page.getByRole('heading', { name: 'Check before you send: serial' })).toBeVisible();
  await page.getByRole('button', { name: 'Send', exact: true }).click();
  await expect(page.getByRole('heading', { name: '2. Delivery evidence' })).toBeVisible();

  await page.getByLabel('Photo file').setInputFiles([
    { name: 'a.png', mimeType: 'image/png', buffer: PNG },
    { name: 'b.png', mimeType: 'image/png', buffer: PNG },
    { name: 'c.png', mimeType: 'image/png', buffer: PNG },
  ]);
  await expect(page.getByText('Photos: 3 of 3 required photos taken')).toBeVisible();

  const canvas = page.getByLabel('Signature drawing surface');
  await canvas.scrollIntoViewIfNeeded();
  const box = await canvas.boundingBox();
  if (!box) throw new Error('signature canvas has no box');
  await page.mouse.move(box.x + 30, box.y + 40);
  await page.mouse.down();
  await page.mouse.move(box.x + 120, box.y + 90, { steps: 5 });
  await page.mouse.move(box.x + 200, box.y + 50, { steps: 5 });
  await page.mouse.up();
  await page.getByRole('button', { name: 'Save signature' }).click();
  await expect(page.getByText('Signature saved.')).toBeVisible();

  await page.getByRole('radio', { name: /Collected/ }).check();
  await page.getByRole('button', { name: 'Review evidence' }).click();
  await expect(page.getByRole('heading', { name: 'Check before you send: evidence' })).toBeVisible();
  await expect(page.getByText('3 photos')).toBeVisible();
  await page.getByRole('button', { name: 'Send', exact: true }).click();

  await expect(page.getByText('Delivery recorded')).toBeVisible();
  await expect(page.getByText(/no action is needed from you/)).toBeVisible();
  await expect(page.getByText('Payment due')).toBeVisible();
  await expect(page.getByText('Order status: Delivered')).toBeVisible();
});
