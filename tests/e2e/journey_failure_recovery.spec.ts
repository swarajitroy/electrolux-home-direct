import { expect, test } from './_pipeline_guard';
import { dbRows } from './support/backend';
import { PNG, enterCard, reachCheckout, signIn } from './support/journey';

test('a declined sandbox card keeps the window held and allows another card', async ({ page, apiGuard }) => {
  apiGuard.allow(409, '/payments/authorizations');
  await reachCheckout(page);
  await expect(page.getByText('Your window is held for you')).toBeVisible();
  await enterCard(page, '4000000000000002');
  await page.getByRole('button', { name: 'Pay and place order' }).click();
  await expect(page.getByRole('button', { name: 'Try another card' })).toBeVisible();
  await expect(page.getByText('Your window is held for you')).toBeVisible();
  expect(dbRows("select count(*) from capacity_hold where status = 'held'")[0][0]).toBeGreaterThan(0);

  await page.getByRole('button', { name: 'Try another card' }).click();
  await enterCard(page, '4242424242424242');
  const created = page.waitForResponse((r) => r.url().endsWith('/orders') && r.request().method() === 'POST');
  await page.getByRole('button', { name: 'Pay and place order' }).click();
  expect((await created).status()).toBe(201);
});

test('a provider timeout shows we are still checking and a retry replays the earlier result', async ({ page, apiGuard }) => {
  apiGuard.allow(503, '/payments/authorizations');
  await reachCheckout(page);
  await enterCard(page, '4000000000000044');
  const auths: number[] = [];
  page.on('response', (r) => {
    if (r.url().endsWith('/payments/authorizations')) auths.push(r.status());
  });
  await page.getByRole('button', { name: 'Pay and place order' }).click();
  await expect(page.getByText('We are still checking').first()).toBeVisible();
  await expect(page.getByText('Your window is held for you')).toBeVisible();

  await page.getByRole('button', { name: 'Check again' }).click();
  await expect(page.getByText('We are still checking').first()).toBeVisible();
  // Same key on retry: the earlier request is replayed, never a second authorization.
  expect(auths.length).toBeGreaterThanOrEqual(2);
  expect(new Set(auths).size).toBe(1);
});

test('a serial mismatch leaves the order undelivered', async ({ page, apiGuard }) => {
  apiGuard.allow(409, '/dispatch-scans');
  await signIn(page, 'crew.lead@homedirect.test');
  await expect(page).toHaveURL(/\/crew\/jobs$/);
  await page.getByRole('link', { name: 'Open job HD-SAMPLE-0001' }).click();
  await page.getByLabel('Serial number of the appliance').fill('SAMPLE-SN-4402'); // belongs to another order's asset
  await page.getByRole('button', { name: 'Scan serial number' }).click();
  await page.getByRole('button', { name: 'Send', exact: true }).click();
  await expect(page.getByRole('alert').first()).toBeVisible();
  await expect(page.getByText('Delivery recorded')).toHaveCount(0);
  expect(dbRows("select status from orders where reference = 'HD-SAMPLE-0001'").flat()).toEqual(['job_sheet_issued']);
});

test('incomplete evidence leaves the order undelivered', async ({ page, apiGuard }) => {
  apiGuard.allow(409, '/delivery-evidence');
  await signIn(page, 'crew.lead@homedirect.test');
  await page.getByRole('link', { name: 'Open job HD-SAMPLE-0004' }).click();
  await expect(page.getByRole('heading', { name: '2. Delivery evidence' })).toBeVisible();
  await page.getByLabel('Photo file').setInputFiles({ name: 'a.png', mimeType: 'image/png', buffer: PNG });
  await page.getByRole('radio', { name: /Collected/ }).check();
  await page.getByRole('button', { name: 'Review evidence' }).click();
  const send = page.getByRole('button', { name: 'Send', exact: true });
  await expect(send).toBeVisible();
  await send.click();
  // Missing signature: the backend never records delivery, whatever the screen allowed.
  expect(dbRows("select count(*) from fulfilment_evidence where order_id = (select id from orders where reference = 'HD-SAMPLE-0004')")[0][0]).toBe(0);
  await expect(page.getByText('Delivery recorded')).toHaveCount(0);
  expect(dbRows("select status from orders where reference = 'HD-SAMPLE-0004'").flat()).toEqual(['dispatched']);
});
