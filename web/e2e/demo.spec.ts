import { test, expect } from '@playwright/test';
import type { Model, Result } from '../src/api';

test('renders the saved findings and supports mobile navigation', async ({ page }) => {
  for (const width of [390, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto('/#home');
    await expect(page.getByRole('heading', { name: /Explore PMOS patterns/ })).toBeVisible();
    await expect(page.getByText('81.69%', { exact: true })).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole('button', { name: 'Open navigation' }).click();
  const circuit = page.waitForResponse(response => new URL(response.url()).pathname === '/api/circuits/study/3');
  await page.getByRole('link', { name: 'Circuit explorer', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Quantum circuit explorer' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Open navigation' })).toHaveAttribute('aria-expanded', 'false');
  expect((await circuit).ok()).toBe(true);
  await expect(page.getByText(/3 qubits · depth/)).toBeVisible();
  await page.getByLabel('Feature budget').selectOption('4');
  await expect(page.getByText(/4 qubits · depth/)).toBeVisible();
  await page.getByRole('button', { name: /Gate .*CX on/ }).first().click();
  await expect(page.getByText(/Applies a controlled operation/)).toBeVisible();
});

test('runs both real saved model types with fictional inputs', async ({ page, request }) => {
  const models: Model[] = await (await request.get('/api/models')).json();
  await page.goto('/#assessment');
  for (const name of ['Logistic Regression', 'QSVC']) {
    const model = models.find(m => m.available && m.scenario === 'symptoms' && m.model === name);
    expect(model).toBeDefined();
    await page.getByLabel('Saved model').selectOption(model!.id);
    await page.getByRole('button', { name: 'Try a fictional example' }).click();
    await expect(page.getByRole('heading', { name: 'Review inputs' })).toBeVisible();
    await page.getByRole('button', { name: 'Next' }).click();
    const prediction = page.waitForResponse(response => new URL(response.url()).pathname.endsWith('/predict'));
    await page.getByRole('button', { name: 'Run analysis' }).click();
    const response = await prediction;
    expect(response.ok()).toBe(true);
    const output: Result = await response.json();
    await expect(page.getByRole('heading', { name: output.experimental_class, exact: true })).toBeVisible();
    await expect(page.getByText(/cannot confirm or rule out PMOS/)).toBeVisible();
    const why = page.getByRole('region', { name: 'Why this prediction?' });
    const chart = why.getByRole('list', { name: 'Largest feature contributions in log-odds' });
    if (name === 'Logistic Regression') {
      expect(output.local_explanation).toBeTruthy();
      const largest = output.local_explanation!.contributions.slice(0, 6);
      await expect(chart.getByRole('listitem')).toHaveCount(largest.length);
      for (const [index, item] of largest.entries()) {
        const row = chart.getByRole('listitem').nth(index);
        await expect(row).toContainText(item.label);
        await expect(row).toContainText(item.contribution < 0 ? 'Lowers the score' :
          item.contribution > 0 ? 'Raises the score' : 'No score change');
      }
      await expect(why.getByText(/raw model-score units before calibration/)).toBeVisible();
      await page.setViewportSize({ width: 390, height: 844 });
      await expect(chart).toBeVisible();
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
    } else {
      expect(output.local_explanation).toBeNull();
      await expect(why.getByText('Individual feature contributions are unavailable for this saved model.')).toBeVisible();
      await expect(chart).toHaveCount(0);
    }
    await expect(page.getByRole('heading', { name: 'Model-wide influential features' })).toBeVisible();
    await page.getByRole('link', { name: 'Return to assessment' }).click();
  }
});

test('validates missing inputs and recovers from an API error', async ({ page }) => {
  await page.goto('/#assessment');
  const next = page.getByRole('button', { name: 'Next' });
  for (let i = 0; i < 3; i++) await next.click();
  await expect(page.getByText(/Enter at least one fictional value/)).toBeVisible();
  await page.route('**/api/models/*/predict', route => route.fulfill({
    status: 503, json: { detail: 'The saved model is temporarily unavailable.' },
  }));
  await page.getByRole('button', { name: 'Try a fictional example' }).click();
  await next.click();
  await page.getByRole('button', { name: 'Run analysis' }).click();
  await expect(page.getByText('The saved model is temporarily unavailable.')).toBeVisible();
  await page.unroute('**/api/models/*/predict');
  await page.getByRole('button', { name: 'Run analysis' }).click();
  await expect(page.getByRole('heading', { name: /PCOS-(positive|negative) class/ })).toBeVisible();
});

test('research tabs and matched comparisons use saved reports', async ({ page }) => {
  await page.goto('/#research');
  await expect(page.getByText('177', { exact: true })).toBeVisible();
  for (const tab of ['Classical ML', 'Quantum ML', 'Feature selection', 'Computational efficiency', 'Limitations']) {
    await page.getByRole('button', { name: tab, exact: true }).click();
    await expect(page.getByRole('heading', { name: tab, exact: true })).toBeVisible();
  }
  await page.getByRole('button', { name: 'QAMO-FS analysis' }).click();
  await expect(page.getByText('81.17%', { exact: true }).first()).toBeVisible();
  await page.getByRole('link', { name: 'Model comparison' }).click();
  await expect(page.getByText(/160 training and 136 evaluation records/)).toBeVisible();
  await page.getByLabel('Comparison metric').selectOption('fit');
  await expect(page.getByRole('img', { name: 'Matched RBF SVM and quantum QSVC results' })).toBeVisible();
  await page.getByRole('link', { name: 'Explainable AI' }).click();
  await expect(page.getByRole('heading', { name: 'Global permutation importance' })).toBeVisible();
  await page.getByRole('link', { name: 'About the project' }).click();
  await expect(page.getByRole('heading', { name: 'System architecture' })).toBeVisible();
});

test('missing optional report keeps the command center usable', async ({ page }) => {
  await page.route('**/api/research/repeated', route => route.fulfill({
    status: 404, json: { detail: 'Saved repeated report is missing.' },
  }));
  await page.goto('/#home');
  await expect(page.getByText('Saved repeated report is missing.')).toBeVisible();
  await expect(page.getByRole('link', { name: 'Start Assessment' })).toBeVisible();
});
