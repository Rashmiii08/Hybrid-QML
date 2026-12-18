import { test, expect } from '@playwright/test';

test('welcome and account forms preserve guest access without submitting credentials', async ({ page }) => {
  const outgoing: string[] = [];
  page.on('request', req => { if (req.method() === 'POST') outgoing.push(req.url()); });
  await page.goto('/');
  await expect(page.getByRole('heading', { name: /New perspectives on PMOS research/ })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Explore Qureva AI' })).toHaveAttribute('href', '#home');
  await page.getByRole('link', { name: 'Sign in', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
  await expect(page.getByLabel('Password', { exact: true })).toBeEnabled();
  await page.getByRole('link', { name: 'Create account' }).click();
  await expect(page.getByRole('heading', { name: 'Create account' })).toBeVisible();
  await expect(page.getByLabel('Confirm password')).toBeEnabled();
  await page.getByRole('main').getByRole('link', { name: 'Continue as Guest' }).click();
  await expect(page.getByRole('heading', { name: /Explore PMOS patterns/ })).toBeVisible();
  expect(outgoing).toEqual([]);
});

test('safe display preferences persist and the mobile drawer supports the keyboard', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/#home');
  const drawer = page.getByRole('button', { name: 'Open navigation' });
  await drawer.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('button', { name: 'Close navigation', exact: true })).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(drawer).toBeFocused();
  await page.keyboard.press('Enter');
  await page.getByRole('link', { name: 'Preferences', exact: true }).click();
  await page.getByRole('checkbox', { name: /Compact layout/ }).check();
  await page.getByRole('checkbox', { name: /Reduce motion/ }).check();
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-density', 'compact');
  await expect(page.locator('html')).toHaveAttribute('data-motion', 'reduced');
  await page.getByRole('button', { name: 'Restore defaults' }).click();
  await expect(page.locator('html')).toHaveAttribute('data-density', 'comfortable');
  await expect(page.locator('html')).toHaveAttribute('data-motion', 'system');
});

test('classical study uses real saved summaries and filters without mixing cohorts', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('response', response => {
    if (response.url().includes('/api/') && !response.ok()) errors.push(`${response.status()} ${response.url()}`);
  });
  await page.goto('/#home');
  await page.getByRole('link', { name: 'View classical study' }).click();
  await expect(page.getByRole('heading', { name: 'Classical optimization' })).toBeVisible();
  await expect(page.getByRole('cell', { name: '84.29%', exact: true })).toBeVisible();
  await page.getByLabel('Optimization scenario').selectOption('diagnostic_assisted');
  await expect(page.getByRole('cell', { name: '91.13%', exact: true })).toBeVisible();
  await expect(page.getByRole('cell', { name: '84.29%', exact: true })).toHaveCount(0);
  expect(errors).toEqual([]);
});

test('missing classical report preserves access to research', async ({ page }) => {
  await page.route('**/api/research/classical', route => route.fulfill({
    status: 404, json: { detail: 'Saved classical report is missing.' },
  }));
  await page.goto('/#research/classical');
  await expect(page.getByText('Saved classical report is missing.')).toBeVisible();
  await page.getByRole('button', { name: 'Reliability', exact: true }).click();
  await expect(page.getByRole('heading', { name: /Retained cases/ })).toBeVisible();
});
