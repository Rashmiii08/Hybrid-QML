import { randomUUID } from 'node:crypto';
import { expect, test, type Page } from '@playwright/test';

const baseURL = 'http://127.0.0.1:4174';
test.use({ baseURL });
const password = 'Fictional demo history passphrase';
const store = '/api/auth/assessments';

async function signUp(page: Page, displayName: string) {
  const email = randomUUID() + '@example.org';
  await page.goto('/#signup');
  await page.getByLabel('Display name').fill(displayName);
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByLabel('Confirm password').fill(password);
  await page.getByRole('button', { name: 'Create account' }).click();
  await expect(page).toHaveURL(/#home$/);
  return email;
}

async function signIn(page: Page, email: string) {
  await page.goto('/#login');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page).toHaveURL(/#home$/);
}

async function saveDemo(page: Page) {
  const save = page.getByRole('button', { name: 'Save Demo Assessment' });
  await expect(save).toBeDisabled();
  await page.getByRole('checkbox', { name: 'These inputs are fictional' }).check();
  await save.click();
  await expect(page.getByText('Demo assessment saved.', { exact: true })).toBeVisible();
}

async function runFictionalExample(page: Page, model: string) {
  await page.goto('/#assessment');
  await page.getByLabel('Saved model').selectOption(model);
  await page.getByRole('button', { name: 'Try a fictional example' }).click();
  await page.getByRole('button', { name: 'Next', exact: true }).click();
  await page.getByRole('button', { name: 'Run analysis' }).click();
  await expect(page.getByRole('heading', { name: /PCOS-(positive|negative) class/ })).toBeVisible();
}

test('saves a real clinical result with warnings, then reopens it in a later session', async ({ page, browser }) => {
  test.setTimeout(50_000);
  const email = await signUp(page, 'Fictional Clinical Demo');
  await page.getByRole('link', { name: 'My Assessments', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'No saved assessments yet' })).toBeVisible();

  await page.goto('/#assessment');
  await page.getByLabel('Saved model').selectOption('clinical-classical-logistic-regression-all.joblib');
  await page.getByRole('spinbutton', { name: 'Age (years)' }).fill('26');
  const next = page.getByRole('button', { name: 'Next', exact: true });
  await next.click();
  await page.getByRole('spinbutton', { name: 'Pulse rate (bpm)' }).fill('45');
  await next.click();
  await next.click();
  await page.getByRole('button', { name: 'Run analysis' }).click();
  const outcome = page.getByRole('heading', { name: /PCOS-(positive|negative) class/ });
  await expect(outcome).toBeVisible();
  const classification = await outcome.innerText();
  await expect(page.getByRole('list', { name: 'Largest feature contributions in log-odds' })).toBeVisible();
  await expect(page.locator('[data-issue="resting_pulse"]')).toBeVisible();
  expect((await (await page.request.get(store)).json()).entries).toHaveLength(0);

  let release!: () => void;
  const held = new Promise<void>(resolve => { release = resolve; });
  let submissions = 0;
  await page.route('**' + store, async route => {
    if (route.request().method() !== 'POST') return route.continue();
    submissions += 1;
    const response = await route.fetch();
    await held;
    await route.fulfill({ response });
  });
  try {
    await page.getByRole('checkbox', { name: 'These inputs are fictional' }).check();
    await page.getByRole('button', { name: 'Save Demo Assessment' }).click();
    await expect(page.getByRole('button', { name: 'Saving demo…' })).toBeDisabled();
    await expect(page.getByText('Demo assessment saved.', { exact: true })).toHaveCount(0);
  } finally {
    release();
  }
  await expect(page.getByText('Demo assessment saved.', { exact: true })).toBeVisible();
  expect(submissions).toBe(1);
  const deepLink = await page.getByRole('link', { name: 'Open saved assessment' }).getAttribute('href');
  expect(deepLink).toMatch(/^#history\/[0-9a-f-]{36}$/);

  const inferences: string[] = [];
  page.on('request', request => {
    if (request.url().endsWith('/predict') || request.url().includes('/assessments/run/')) inferences.push(request.url());
  });
  await page.goto('/' + deepLink);
  await expect(page.getByRole('heading', { name: classification, exact: true })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Historical model-level evaluation' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Why this prediction?' })).toHaveCount(0);
  await page.reload();
  await expect(page.locator('[data-issue="resting_pulse"]')).toBeVisible();
  await expect(page.getByText('45', { exact: true })).toBeVisible();
  expect(await page.evaluate(() => localStorage.length)).toBe(0);

  await page.goto('/#profile');
  await page.getByRole('button', { name: 'Sign out' }).click();
  await expect(page).toHaveURL(/#welcome$/);
  await page.goto('/' + deepLink);
  await expect(page.getByRole('heading', { name: 'Sign in to view saved demonstrations' })).toBeVisible();
  await signIn(page, email);
  await page.getByRole('link', { name: 'My Assessments', exact: true }).click();
  await expect(page.getByLabel('Saved assessment count')).toHaveText('1 of 50 saved demonstrations');
  await page.getByRole('link', { name: 'Open details' }).click();
  await expect(page.getByRole('heading', { name: classification, exact: true })).toBeVisible();
  expect(inferences).toHaveLength(0);

  const otherContext = await browser.newContext({ baseURL });
  try {
    const other = await otherContext.newPage();
    await signUp(other, 'Separate Fictional Account');
    await other.goto('/#history');
    await expect(other.getByRole('heading', { name: 'No saved assessments yet' })).toBeVisible();
    await other.goto('/' + deepLink);
    await expect(other.getByText('Saved demonstration not found.')).toBeVisible();
    await expect(other.getByRole('heading', { name: classification, exact: true })).toHaveCount(0);
  } finally {
    await otherContext.close();
  }
});

test('saves and distinguishes QSVC and both reliability outcomes, then deletes on mobile', async ({ page }) => {
  test.setTimeout(50_000);
  await page.setViewportSize({ width: 390, height: 844 });
  await signUp(page, 'Fictional Quantum Review');
  await runFictionalExample(page, 'symptoms-matched-qsvc-2.joblib');
  await saveDemo(page);

  await page.goto('/#reliability');
  const run = page.getByRole('button', { name: 'Run reliability assessment' });
  await run.click();
  await expect(page.getByRole('heading', { name: 'Experimental PCOS-negative class' })).toBeVisible();
  await saveDemo(page);
  await page.getByLabel('Example', { exact: true }).selectOption('abstention');
  await run.click();
  await expect(page.getByRole('heading', { name: 'Abstained · no class assigned' })).toBeVisible();
  await saveDemo(page);

  await page.getByRole('button', { name: 'Open navigation' }).click();
  await page.getByRole('link', { name: 'My Assessments', exact: true }).click();
  await expect(page.getByLabel('Saved assessment count')).toHaveText('3 of 50 saved demonstrations');
  const abstention = page.getByRole('article').filter({ hasText: 'Reliability abstention' });
  await expect(page.getByRole('article').filter({ hasText: 'Reliability classification' })).toHaveCount(1);
  await expect(page.getByRole('article').filter({ hasText: 'Saved-model classification' })).toContainText('QSVC');
  await abstention.getByRole('link', { name: 'Open details' }).click();
  await expect(page.getByRole('heading', { name: 'Abstained · no class assigned' })).toBeVisible();
  await expect(page.getByText(/Calibrated reliability policy/)).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Historical model-level evaluation' })).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await page.getByRole('button', { name: 'Delete record' }).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog.getByRole('button', { name: 'Cancel' })).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(dialog).toHaveCount(0);
  await expect(page.getByRole('heading', { name: 'Abstained · no class assigned' })).toBeVisible();
  await page.getByRole('button', { name: 'Delete record' }).click();
  await dialog.getByRole('button', { name: 'Delete permanently' }).click();
  await expect(page.getByLabel('Saved assessment count')).toHaveText('2 of 50 saved demonstrations');

  await page.getByRole('button', { name: 'Clear history', exact: true }).click();
  await dialog.getByRole('button', { name: 'Clear history permanently' }).click();
  await expect(page.getByRole('heading', { name: 'No saved assessments yet' })).toBeVisible();
  await page.reload();
  await expect(page.getByRole('heading', { name: 'No saved assessments yet' })).toBeVisible();
});

test('keeps guest predictions available and reserves history for accounts', async ({ page }) => {
  await runFictionalExample(page, 'symptoms-classical-logistic-regression-all.joblib');
  await expect(page.getByRole('button', { name: 'Save Demo Assessment' })).toHaveCount(0);
  await page.getByRole('link', { name: 'My Assessments', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Sign in to view saved demonstrations' })).toBeVisible();
  expect((await page.request.get(store)).status()).toBe(401);
});
