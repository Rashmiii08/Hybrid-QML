import { test, expect } from '@playwright/test';
import type { Circuit, Repeated } from '../src/api';

test('both diagram views preserve backend gate order, selection, and source details', async ({ page, request }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.goto('/#circuit');
  const diagram = page.getByRole('region', { name: 'Qiskit circuit diagram' });
  await expect(page.getByRole('button', { name: '3D' })).toHaveAttribute('aria-pressed', 'true');
  const source = page.getByLabel('Circuit source');
  const saved = await source.locator('option').nth(1).getAttribute('value');
  expect(saved).toBeTruthy();

  for (const choice of ['3', '2', '4', saved!]) {
    if (choice === saved) await source.selectOption(saved);
    else await page.getByLabel('Feature budget').selectOption(choice);
    const path = choice === saved ? 'models/' + encodeURIComponent(choice) + '/circuit' : 'circuits/study/' + choice;
    const circuit: Circuit = await (await request.get('/api/' + path)).json();
    await expect(page.getByText(`${circuit.qubits} qubits · depth ${circuit.depth} ·`, { exact: false })).toBeVisible();
    const labels = circuit.gates.map((gate, i) =>
      `Gate ${i + 1}: ${gate.name.toUpperCase()} on ${gate.wires.map(n => 'q' + n).join(', ')}`);
    const buttons = diagram.getByRole('button');
    await expect(buttons).toHaveCount(labels.length);
    expect(await buttons.evaluateAll(nodes => nodes.map(n => n.getAttribute('aria-label')))).toEqual(labels);
    const index = circuit.gates.findIndex(g => g.name === 'p');
    await buttons.nth(index).click();
    await expect(page.getByText(circuit.gates[index].parameters.join(', '), { exact: true })).toBeVisible();
    await page.getByRole('button', { name: '2D' }).click();
    await expect(buttons.nth(index)).toHaveAttribute('aria-pressed', 'true');
    await page.getByRole('button', { name: 'Next gate' }).click();
    await expect(buttons.nth(index + 1)).toHaveAttribute('aria-pressed', 'true');
    await page.getByRole('button', { name: '3D' }).click();
  }
  const plane = diagram.locator('.gate-plane');
  const initial = await plane.evaluate(el => getComputedStyle(el).transform);
  await page.getByRole('button', { name: 'Rotate right' }).click();
  await expect(plane).not.toHaveCSS('transform', initial);
  await page.getByRole('button', { name: 'Zoom in' }).click();
  await expect(page.getByRole('button', { name: 'Reset view' })).toHaveText('120%');
  await page.getByRole('button', { name: 'Reset view' }).click();
  await expect(plane).toHaveCSS('transform', initial);
});

test('keyboard selection displays the matching outer-fold score, then restores the mean', async ({ page, request }) => {
  const data: Repeated = await (await request.get('/api/research/repeated')).json();
  await page.goto('/#home');
  const scores = data.folds.map(fold =>
    fold.results.find(row => row.method === 'Original adaptive QAMO-FS')!.metrics.balanced_accuracy);
  const label = page.locator('.fold-legend strong').first();
  for (const [i, score] of scores.entries()) {
    await page.getByRole('button', { name: 'Show outer fold ' + (i + 1) }).press('Enter');
    await expect(label).toHaveText((100 * score).toFixed(2) + '%');
  }
  await page.getByRole('button', { name: 'Mean' }).click();
  await expect(label).toHaveText((100 * scores.reduce((a,b) => a + b) / scores.length).toFixed(2) + '%');
});
