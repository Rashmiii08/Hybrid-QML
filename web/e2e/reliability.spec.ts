import { test, expect } from '@playwright/test';

test('shows full coverage and retained results as distinct evaluations', async ({ page }) => {
  await page.goto('/#research');
  await page.getByRole('button', { name: 'Reliability', exact: true }).click();
  await expect(page.getByRole('heading', { name: /Full coverage/ })).toBeVisible();
  await expect(page.getByRole('heading', { name: /Retained cases/ })).toBeVisible();
  await expect(page.getByText('79.67%', { exact: true })).toBeVisible();
  await expect(page.getByText('86.33%', { exact: true })).toBeVisible();
  await expect(page.getByRole('img', { name: /retained classification error/ })).toBeVisible();
  await page.getByLabel('Reliability model').selectOption('Hybrid average');
  await expect(page.getByText('81.69%', { exact: true })).toBeVisible();
});

test('classifies and abstains using the verified saved policy on mobile', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/#reliability');
  await expect(page.getByRole('heading', { name: 'Reliability assessment' })).toBeVisible();
  const run = page.getByRole('button', { name: 'Run reliability assessment' });
  await run.click();
  await expect(page.getByRole('heading', { name: 'Experimental PCOS-negative class' })).toBeVisible();
  await expect(page.getByRole('list', { name: 'Largest feature contributions in log-odds' })).toBeVisible();
  await expect(page.getByText(/reliability policy uses a calibrated probability/)).toBeVisible();
  await page.getByLabel('Example', { exact: true }).selectOption('abstention');
  await run.click();
  await expect(page.getByRole('heading', { name: 'Abstained · no class assigned' })).toBeVisible();
  await expect(page.getByText(/calibrated score fell within the saved uncertainty margin/)).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Why this prediction?' })).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await page.getByRole('link', { name: 'Original assessment', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'PMOS assessment', exact: true })).toBeVisible();
});

test('does not enable live decisions when the bundle is unavailable', async ({ page }) => {
  await page.route('**/api/reliability/examples', route => route.fulfill({
    status: 503, json: { detail: 'The verified reliability demo export is missing.' },
  }));
  await page.goto('/#reliability');
  await expect(page.getByText('The verified reliability demo export is missing.')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Run reliability assessment' })).toHaveCount(0);
  await expect(page.getByRole('link', { name: 'Original assessment' })).toBeVisible();
});
