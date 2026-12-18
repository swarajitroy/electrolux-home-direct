import { expect, test } from './_pipeline_guard';

test('daniel checks HD1 1AA and chooses a delivery window from a backend offer', async ({ page }) => {
  await page.goto('/login');
  await page.getByLabel('Email address').fill('daniel@homedirect.test');
  await page.getByLabel('Password').fill('HomeDirect!2026');
  await page.getByRole('main').getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('banner').getByText('Signed in')).toBeVisible();

  await expect(page.getByRole('heading', { name: 'Find an appliance that fits and can be delivered', level: 1 })).toBeVisible();
  await expect(page.getByLabel('Delivery postcode')).toHaveAttribute('autocomplete', 'postal-code');
  await page.getByLabel('Delivery postcode').fill('HD1 1AA');
  await page.getByRole('button', { name: 'Check delivery' }).click();

  await expect(page.getByText('Delivery confirmed')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Frost-free fridge freezer' })).toBeVisible();
  await expect(page.getByRole('heading', { name: '8 kg washing machine' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Built-under dishwasher' })).toBeVisible();
  await expect(page.getByText('Price: €1,299.00').or(page.getByText(/Price: .*1,299\.00/)).first()).toBeVisible();
  await expect(page.getByText(/Price: .*749\.00/)).toBeVisible();
  await expect(page.getByText(/Earliest delivery window:/).first()).toBeVisible();
  await expect(page.getByText(/No delivery window is available for this product right now/)).toBeVisible();
  await expect(page.getByRole('button', { name: 'All (5)' })).toBeVisible();

  await page.getByRole('button', { name: 'Choose delivery window for Frost-free fridge freezer' }).click();
  await expect(page).toHaveURL(/\/delivery-window$/);
  await expect(page.getByRole('heading', { name: 'Choose a delivery window', level: 1 })).toBeVisible();
});

test('an unknown postcode gets the not covered state', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Delivery postcode').fill('ZZ9 9ZZ');
  await page.getByRole('button', { name: 'Check delivery' }).click();
  await expect(page.getByText('We could not confirm delivery to this postcode')).toBeVisible();
  await expect(page.getByText('Error: Postcode: enter the postcode where the appliance will be delivered.')).toBeVisible();
});
