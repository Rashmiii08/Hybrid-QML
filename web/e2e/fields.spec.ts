import { expect, test } from '@playwright/test';

test('validates measurements and sends the selected category codes and unknowns', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/#assessment');
  const age = page.getByRole('spinbutton', { name: 'Age (years)' });
  const next = page.getByRole('button', { name: 'Next' });
  await age.fill('-2');
  await next.click();
  await expect(age).toBeFocused();
  await expect(age).toHaveAttribute('aria-invalid', 'true');
  await expect(page.locator('[data-kind="invalid"]')).toContainText('Enter a value greater than zero');
  await age.fill('26');
  await next.click();

  const cycle = page.getByRole('group', { name: 'Menstrual cycle regularity' });
  await expect(cycle.getByRole('radio', { name: 'Unknown' })).toBeChecked();
  await cycle.getByRole('radio', { name: 'Irregular' }).check();
  await page.getByRole('group', { name: 'Weight gain' }).getByRole('radio', { name: 'No', exact: true }).check();
  await next.click();
  await expect(page.getByText('Irregular', { exact: true })).toBeVisible();
  await next.click();

  const prediction = page.waitForRequest('**/api/models/*/predict');
  await page.getByRole('button', { name: 'Run analysis' }).click();
  expect((await prediction).postDataJSON().inputs).toMatchObject({
    'Age (yrs)': 26, 'Cycle(R/I)': 4, 'Weight gain(Y/N)': 0, 'Weight (Kg)': null,
  });
  await expect(page.getByRole('heading', { name: /PCOS-(positive|negative) class/ })).toBeVisible();
});
