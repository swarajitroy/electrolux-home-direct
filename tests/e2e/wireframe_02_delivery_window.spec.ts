import { expect, test } from './_pipeline_guard';

test('daniel picks the first returned window and continues to fit check', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Email address').fill('daniel@homedirect.test');
  await page.getByLabel('Password').fill('HomeDirect!2026');
  await page.getByRole('main').getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('banner').getByText('Signed in')).toBeVisible();

  await page.getByLabel('Delivery postcode').fill('HD1 1AA');
  await page.getByRole('button', { name: 'Check delivery' }).click();
  await page.getByRole('button', { name: 'Choose delivery window for 8 kg washing machine' }).click();
  await expect(page).toHaveURL(/\/delivery-window$/);

  const radios = page.getByRole('radio', { name: /to/ });
  await expect(radios.first()).toBeVisible();
  await expect(page.getByText(/delivery windows found for delivery/)).toBeVisible();
  await expect(page.getByText(/Last confirmed/).first()).toBeVisible();

  await page.getByRole('checkbox', { name: /Installation/ }).check();
  await page.getByRole('checkbox', { name: /Haul-away/ }).check();
  await page.getByRole('button', { name: 'Update windows' }).click();
  await expect(page.getByText(/found for delivery, installation, haul-away/)).toBeVisible();
  await page.getByRole('checkbox', { name: /Haul-away/ }).uncheck();
  await page.getByRole('button', { name: 'Update windows' }).click();
  await expect(page.getByText(/found for delivery, installation\./)).toBeVisible();

  const summary = page.getByRole('complementary', { name: 'Your selection' });
  await expect(summary.getByText('Not chosen yet')).toBeVisible();
  await expect(summary.getByText('8 kg washing machine')).toBeVisible();
  await expect(summary.getByText('HD1 1AA')).toBeVisible();

  const first = radios.first();
  const label = (await first.locator('xpath=ancestor::label').locator('.t').textContent()) ?? '';
  expect(label).not.toBe('');
  await first.check();
  await expect(summary.getByText(label)).toBeVisible();
  await expect(page.getByText(/held for you only when you review your order/)).toBeVisible();

  // The fit-check page is built by a later task; until it is mounted the app's catch-all
  // redirects away, so assert the shopper was routed to /fit-check rather than where it ends up.
  const visited: string[] = [];
  page.on('framenavigated', (frame) => visited.push(new URL(frame.url()).pathname));
  await page.getByRole('button', { name: 'Continue to fit and add-ons' }).click();
  await expect.poll(() => visited).toContain('/fit-check');
});

test('an anonymous shopper is asked to sign in before continuing', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Delivery postcode').fill('HD1 1AA');
  await page.getByRole('button', { name: 'Check delivery' }).click();
  await page.getByRole('button', { name: 'Choose delivery window for 8 kg washing machine' }).click();
  await page.getByRole('radio', { name: /to/ }).first().check();
  await page.getByRole('button', { name: 'Continue to fit and add-ons' }).click();
  const heading = page.getByRole('heading', { name: 'Sign in to continue' });
  await expect(heading).toBeFocused();
  await page.getByRole('button', { name: 'Close sign-in dialog' }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
});
