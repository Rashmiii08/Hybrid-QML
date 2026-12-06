import { expect, test } from '@playwright/test';

test('keeps fictional answers available when returning from a result', async ({ page }) => {
  await page.goto('/#assessment');
  await page.getByRole('button', { name: 'Try a fictional example' }).click();
  await expect(page.getByRole('heading', { name: 'Review inputs' })).toBeFocused();
  await page.getByRole('button', { name: 'Next' }).click();
  await expect(page.getByRole('heading', { name: 'Run analysis' })).toBeFocused();
  await page.getByRole('button', { name: 'Run analysis' }).click();
  await expect(page.getByRole('heading', { name: /PCOS-(positive|negative) class/ })).toBeVisible();
  await page.getByRole('link', { name: 'Return to assessment' }).click();
  await expect(page.getByRole('heading', { name: 'Review inputs' })).toBeVisible();
  await expect(page.getByText('26', { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Previous' }).click();
  await expect(page.getByRole('heading', { name: 'Symptoms & measurements' })).toBeFocused();
});

test('mobile drawer isolates keyboard focus and a circuit gate can be selected by keyboard', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/#home');
  await page.getByRole('button', { name: 'Open navigation' }).click();
  const drawer = page.getByRole('dialog', { name: 'Workspace navigation' });
  await expect(drawer).toBeVisible();
  await expect(page.locator('.workspace')).toHaveAttribute('inert', '');
  await drawer.getByRole('link', { name: 'Preferences' }).focus();
  await page.keyboard.press('Tab');
  await expect(drawer.getByRole('link', { name: 'Qureva AI' })).toBeFocused();
  await page.keyboard.press('Shift+Tab');
  await expect(drawer.getByRole('link', { name: 'Preferences' })).toBeFocused();
  await drawer.getByRole('link', { name: 'Circuit explorer' }).click();
  const diagram = page.getByRole('region', { name: 'Qiskit circuit diagram' });
  await expect(diagram).toBeVisible();
  const gate = diagram.getByRole('button', { name: /Gate .*CX on/ }).first();
  await gate.focus();
  await page.keyboard.press('Enter');
  await expect(gate).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByText(/Applies a controlled operation/)).toBeVisible();
});

test('reviewed reliability controls show real saved points and a nearby decision', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/#research/reliability');
  const coverage = page.getByLabel('Training-policy coverage target');
  await expect(page.getByText('79.67%', { exact: true })).toBeVisible();
  await coverage.selectOption('0.7');
  await expect(page.getByText('79.67%', { exact: true })).toHaveCount(0);
  const plot = page.getByRole('img', { name: 'Observed coverage versus retained classification error' });
  await plot.locator('.recharts-scatter-symbol').first().hover();
  await expect(plot.locator('.recharts-tooltip-wrapper')).toBeVisible();
  await page.goto('/#reliability');
  await page.getByLabel('Example', { exact: true }).selectOption('abstention');
  const run = page.getByRole('button', { name: 'Run reliability assessment' });
  await run.click();
  const outcome = page.getByRole('heading', { name: 'Abstained · no class assigned' });
  await expect(outcome).toBeVisible();
  const button = (await run.boundingBox())!;
  const decision = (await outcome.boundingBox())!;
  expect(decision.y - button.y).toBeLessThan(125);
  await page.getByText('View fictional input values', { exact: true }).click();
  await expect(page.getByText('Body mass index (kg/m²)', { exact: true })).toBeVisible();
});
