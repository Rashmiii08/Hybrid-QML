import { expect, test, type Page } from '@playwright/test';

const clinical = 'clinical-classical-logistic-regression-all.joblib';
const diagnostic = 'diagnostic_assisted-classical-logistic-regression-all.joblib';
const diagnosticQsvc = 'diagnostic_assisted-matched-qsvc-2.joblib';

function measurement(page: Page, name: string) {
  return page.locator('input[type=number][name="' + name + '"]');
}

function note(page: Page, code: string) {
  return page.locator('[data-issue="' + code + '"]');
}

async function selectModel(page: Page, id: string) {
  await page.getByLabel('Saved model').selectOption(id);
  await expect(page.getByRole('heading', { name: 'Basic information' })).toBeVisible();
}

test('uses resting pulse guidance and saved model support independently on mobile', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const predictions: string[] = [];
  page.on('request', request => {
    if (request.url().endsWith('/predict')) predictions.push(request.url());
  });
  await page.goto('/#assessment');
  await selectModel(page, clinical);
  await measurement(page, 'Age (yrs)').fill('26');
  const next = page.getByRole('button', { name: 'Next' });
  await next.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('heading', { name: 'Symptoms & measurements' })).toBeFocused();

  const pulse = page.getByRole('spinbutton', { name: 'Pulse rate (bpm)' });
  await pulse.fill('45');
  const warning = note(page, 'resting_pulse');
  await expect(warning).toContainText('60–100 bpm');
  await expect(warning.getByRole('link', { name: /American Heart Association/ })).toBeVisible();
  await expect(warning).toHaveAttribute('data-blocking', 'false');
  await expect(pulse).toHaveAccessibleDescription(/Unusual measurement/);
  await expect(pulse).toHaveAttribute('aria-invalid', 'false');
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);

  const checked = page.waitForResponse(response => response.url().endsWith('/validate')
    && response.request().postDataJSON().inputs['Pulse rate(bpm)'] === 60);
  await pulse.fill('60');
  expect((await checked).ok()).toBeTruthy();
  await expect(warning).toHaveCount(0);
  await expect(note(page, 'outside_training')).toHaveCount(0);

  await pulse.fill('100');
  await expect(note(page, 'outside_training')).toContainText('13–82');
  await expect(warning).toHaveCount(0);
  await next.focus();
  await page.keyboard.press('Enter');
  await expect(pulse).toBeFocused();
  await expect(pulse).toHaveAttribute('aria-invalid', 'true');
  await expect(page.getByRole('heading', { name: 'Review inputs' })).toHaveCount(0);
  expect(predictions).toHaveLength(0);

  await pulse.fill('45');
  await next.click();
  await expect(page.getByRole('heading', { name: 'Review inputs' })).toBeFocused();
  await expect(warning).toBeVisible();
  await expect(note(page, 'imputation')).toContainText('estimates fitted on training data');
  await next.click();
  await expect(page.getByRole('heading', { name: 'Run analysis' })).toBeFocused();
  await expect(warning).toBeVisible();
  await page.getByRole('button', { name: 'Run analysis' }).click();
  await expect(page.getByRole('heading', { name: /PCOS-(positive|negative) class/ })).toBeVisible();
  await expect(warning).toBeVisible();
  await expect(note(page, 'imputation')).toBeVisible();
  expect(predictions).toHaveLength(1);
});

test('checks arithmetic and explains uncertainty in laboratory interpretation', async ({ page }) => {
  await page.goto('/#assessment');
  await selectModel(page, clinical);
  await measurement(page, 'Weight (Kg)').fill('64');
  await measurement(page, 'Height(Cm)').fill('162');
  await measurement(page, 'BMI').fill('29');
  const next = page.getByRole('button', { name: 'Next' });
  await next.click();
  await expect(note(page, 'bmi_mismatch')).toContainText('Conflicting measurements');
  await expect(measurement(page, 'BMI')).toHaveAttribute('aria-invalid', 'true');
  await expect(measurement(page, 'Weight (Kg)')).toBeFocused();
  await measurement(page, 'BMI').fill('24.4');
  await next.click();

  await measurement(page, 'BP _Systolic (mmHg)').fill('88');
  await measurement(page, 'BP _Diastolic (mmHg)').fill('90');
  await expect(note(page, 'bp_order')).toContainText('must exceed');
  await measurement(page, 'BP _Systolic (mmHg)').fill('110');
  await measurement(page, 'Hip(inch)').fill('40');
  await measurement(page, 'Waist(inch)').fill('32');
  await measurement(page, 'Waist:Hip Ratio').fill('0.9');
  await expect(note(page, 'waist_hip_mismatch')).toContainText('waist ÷ hip');
  await measurement(page, 'Waist:Hip Ratio').fill('0.8');
  await measurement(page, 'FSH(mIU/mL)').fill('6');
  await measurement(page, 'LH(mIU/mL)').fill('3');
  await measurement(page, 'FSH/LH').fill('2.5');
  await expect(note(page, 'fsh_lh_mismatch')).toContainText('FSH ÷ LH');
  await measurement(page, 'FSH/LH').fill('2');
  await measurement(page, 'PRG(ng/mL)').fill('5');
  await expect(page.getByText(/workbook does not expand PRG/)).toBeVisible();
  await next.click();
  await expect(page.getByRole('heading', { name: 'Review inputs' })).toBeFocused();
  await expect(page.locator('[data-kind="conflict"]')).toHaveCount(0);
  await expect(note(page, 'laboratory')).toContainText('Clinical interpretation unavailable');
  await expect(note(page, 'laboratory')).toHaveAttribute('data-blocking', 'false');
});

test('blocks malformed numbers and reloads model-specific checks when switching to QSVC', async ({ page }) => {
  await page.goto('/#assessment');
  await selectModel(page, diagnostic);
  const weight = measurement(page, 'Weight (Kg)');
  await weight.pressSequentially('1e');
  await expect(note(page, 'number_format')).toBeVisible();
  const next = page.getByRole('button', { name: 'Next' });
  await next.click();
  await expect(weight).toBeFocused();
  await weight.fill('0');
  await expect(note(page, 'positive')).toBeVisible();
  await weight.fill('64');
  await next.click();

  const count = page.getByRole('spinbutton', { name: 'Left ovary follicle count' });
  await count.fill('17');
  await expect(count).toHaveAccessibleDescription(/0–22/);
  await next.click();
  await expect(page.getByRole('heading', { name: 'Review inputs' })).toBeVisible();
  await expect(note(page, 'outside_training')).toHaveCount(0);

  await selectModel(page, diagnosticQsvc);
  await next.click();
  await expect(weight).toHaveCount(0);
  await expect(count).toHaveValue('');
  await count.fill('17');
  await expect(note(page, 'outside_training')).toContainText('0–16');
  await next.click();
  await expect(count).toBeFocused();
  await count.fill('8');
  await next.click();
  await next.click();
  await page.getByRole('button', { name: 'Run analysis' }).click();
  await expect(page.getByRole('heading', { name: /PCOS-(positive|negative) class/ })).toBeVisible();
  await expect(note(page, 'diagnostic')).toBeVisible();
});
