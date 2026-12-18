import { expect, test } from './_pipeline_guard';
import { dbRows, freshSerial, runWorkerOnce } from './support/backend';
import { PNG, drawSignature, enterCard, reachCheckout, signIn } from './support/journey';

test('purchase to delivery across daniel, crew.lead and sara.care', async ({ browser }) => {
  const serial = freshSerial();

  // --- daniel buys: postcode -> offers -> window -> fit check -> checkout with the sandbox approve card.
  const shopper = await (await browser.newContext()).newPage();
  const summary = await reachCheckout(shopper);
  await expect(summary.getByText('Total')).toBeVisible();
  await enterCard(shopper, '4242424242424242');
  const orderResponse = shopper.waitForResponse((r) => r.url().endsWith('/orders') && r.request().method() === 'POST');
  await shopper.getByRole('button', { name: 'Pay and place order' }).click();
  const created = await orderResponse;
  expect(created.status()).toBe(201);
  const order = (await created.json()) as { id: string; reference: string };
  expect(order.reference).toMatch(/^HD-/);
  await expect(shopper).toHaveURL(new RegExp(`/orders/${order.id}$`));
  await expect(shopper.getByText(order.reference).first()).toBeVisible();

  // Worker chain part 1: capacity.reserved -> job sheet -> work item -> partner -> job_sheet_issued.
  runWorkerOnce();
  expect(dbRows("select status from job_sheet_version where order_id = replace(?, '-', '')", [order.id]).flat()).toContain('sent');

  // --- crew.lead opens the new order and records the dispatch scan and evidence.
  const crew = await (await browser.newContext()).newPage();
  await signIn(crew, 'crew.lead@homedirect.test');
  await expect(crew).toHaveURL(/\/crew\/jobs$/);
  await crew.getByRole('link', { name: `Open job ${order.reference}` }).click();
  await expect(crew.getByText(`Job reference: ${order.reference}`)).toBeVisible();
  await expect(crew.getByRole('button', { name: /capture/i })).toHaveCount(0);
  await crew.getByLabel('Serial number of the appliance').fill(serial);
  await crew.getByRole('button', { name: 'Scan serial number' }).click();
  await crew.getByRole('button', { name: 'Send', exact: true }).click();
  await expect(crew.getByRole('heading', { name: '2. Delivery evidence' })).toBeVisible();
  await crew.getByLabel('Photo file').setInputFiles([1, 2, 3].map((n) => ({ name: `p${n}.png`, mimeType: 'image/png', buffer: PNG })));
  await expect(crew.getByText('Photos: 3 of 3 required photos taken')).toBeVisible();
  await drawSignature(crew);
  await crew.getByRole('button', { name: 'Save signature' }).click();
  await expect(crew.getByText('Signature saved.')).toBeVisible();
  await crew.getByRole('radio', { name: /Collected/ }).check();
  await crew.getByRole('button', { name: 'Review evidence' }).click();
  await crew.getByRole('button', { name: 'Send', exact: true }).click();
  await expect(crew.getByText('Delivery recorded')).toBeVisible();
  await expect(crew.getByRole('button', { name: /capture/i })).toHaveCount(0);

  // Worker chain part 2: asset registration, evidence processing, delivered notice.
  runWorkerOnce();
  const works = dbRows('select work_type from work_item').flat();
  expect(works).toEqual(expect.arrayContaining(['job_sheet_delivery', 'asset_registration', 'notification_delivery']));
  expect(dbRows('select registration_status from asset where serial_number = ?', [serial]).flat()).toEqual(['registered']);
  expect(
    dbRows("select count(*) from notification_delivery where kind = 'delivered' and order_id = replace(?, '-', '')", [order.id])[0][0],
  ).toBe(1);

  // --- sara.care sees the order record: serial scan, evidence, asset registered, payment status; no capture control.
  const care = await (await browser.newContext()).newPage();
  await signIn(care, 'sara.care@homedirect.test');
  await expect(care).toHaveURL(/\/care$/);
  await care.goto(`/care/orders/${order.id}`);
  await expect(care.getByRole('heading', { name: `Order ${order.reference}` })).toBeVisible();
  const evidence = care.getByRole('table', { name: 'Dispatch and evidence status' });
  await expect(evidence.getByRole('rowheader', { name: 'Dispatch serial scan' })).toBeVisible();
  await expect(evidence.getByRole('rowheader', { name: 'Photos' })).toBeVisible();
  await expect(evidence.getByText('Old unit collected')).toBeVisible();
  const asset = care.locator('section[aria-labelledby="asset-h"]');
  await expect(asset.locator('.cw-chip', { hasText: 'Registered' })).toBeVisible();
  await expect(asset.getByText(serial)).toBeVisible();
  await expect(care.locator('section[aria-labelledby="payment-h"]')).toBeVisible();
  await expect(care.getByRole('button', { name: /capture|refund|edit|override/i })).toHaveCount(0);

  // --- daniel sees Delivered, Old unit collected, registered, and no certificate wording.
  await shopper.goto(`/orders/${order.id}`);
  await expect(shopper.getByText('Old unit collected').first()).toBeVisible();
  await expect(shopper.getByText('Delivered', { exact: true }).first()).toBeVisible();
  await expect(shopper.getByText(serial)).toBeVisible();
  await expect(shopper.getByText(/certificate/i)).toHaveCount(0);
});
