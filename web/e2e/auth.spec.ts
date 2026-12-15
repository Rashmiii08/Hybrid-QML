import { randomUUID } from 'node:crypto';
import { expect, test, type Page } from '@playwright/test';

test.use({ baseURL: 'http://127.0.0.1:4174' });

const password = 'Fictional research phrase';
const newEmail = () => randomUUID() + '@example.org';

async function signIn(page: Page, email: string, secret: string) {
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password', { exact: true }).fill(secret);
  await page.getByRole('button', { name: 'Sign in' }).click();
}

async function sessionCookie(page: Page) {
  const cookie = (await page.context().cookies()).find(c => c.name === 'qureva_session');
  expect(cookie).toMatchObject({ httpOnly: true, sameSite: 'Strict' });
  return cookie!.value;
}

test('signup checks confirmation, persists after reload and invalidates the session on sign out', async ({ page, request }) => {
  const email = newEmail();
  await page.goto('/#signup');
  await page.getByLabel('Display name').fill('Demo Researcher');
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByLabel('Confirm password').fill('Different phrase');
  const create = page.getByRole('button', { name: 'Create account' });
  await create.click();
  await expect(page.getByRole('alert')).toHaveText('Passwords do not match.');
  await page.getByLabel('Confirm password').fill(password);
  await create.click();
  await expect(page).toHaveURL(/#home$/);
  const token = await sessionCookie(page);
  await page.reload();
  await page.getByRole('link', { name: 'Profile', exact: true }).click();
  await expect(page.getByText('Demo Researcher', { exact: true })).toBeVisible();
  await expect(page.getByText(email, { exact: true })).toBeVisible();
  expect(await page.evaluate(() => localStorage.length)).toBe(0);

  const otherTab = await page.context().newPage();
  await otherTab.goto('/#profile');
  await expect(otherTab.getByText(email, { exact: true })).toBeVisible();
  await page.getByRole('button', { name: 'Sign out' }).click();
  await expect(page).toHaveURL(/#welcome$/);
  await expect(otherTab.getByRole('heading', { name: 'Guest access' })).toBeVisible();
  await expect(otherTab.getByText(email, { exact: true })).toHaveCount(0);
  await otherTab.close();
  // Checking the old cookie independently distinguishes revocation from browser cleanup.
  const revoked = await request.get('/api/auth/profile', { headers: { Cookie: 'qureva_session=' + token } });
  expect(revoked.status()).toBe(401);
  expect((await page.context().cookies()).some(c => c.name === 'qureva_session')).toBe(false);
});

test('mobile password change rotates the cookie, revokes a second session and requires the new password', async ({ page, request }) => {
  const email = newEmail();
  const replacement = 'A different fictional phrase';
  // The request fixture has its own cookie jar, independent of the mobile browser.
  const signup = await request.post('/api/auth/signup', {
    data: { display_name: 'Mobile Demo', email, password }, headers: { 'X-Qureva-Request': '1' },
  });
  expect(signup.status()).toBe(201);
  expect((await request.get('/api/auth/profile')).status()).toBe(200);

  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/#profile');
  await expect(page.getByRole('heading', { name: 'Guest access' })).toBeVisible();
  await expect(page.getByLabel('Current password')).toHaveCount(0);
  await page.getByRole('main').getByRole('link', { name: 'Sign in' }).click();
  await signIn(page, email, password);
  await expect(page).toHaveURL(/#home$/);
  const previous = await sessionCookie(page);
  await page.getByRole('button', { name: 'Open navigation' }).click();
  await page.getByRole('link', { name: 'Profile', exact: true }).click();
  await page.getByLabel('Current password').fill(password);
  await page.getByLabel('New password', { exact: true }).fill(replacement);
  await page.getByLabel('Confirm new password').fill(replacement);
  await page.getByRole('button', { name: 'Change password' }).click();
  await expect(page.getByText('Password changed. Other sessions have been signed out.')).toBeVisible();
  await expect(page.getByLabel('Current password')).toHaveValue('');
  expect(await sessionCookie(page)).not.toBe(previous);
  expect((await request.get('/api/auth/profile')).status()).toBe(401);
  expect((await page.request.get('/api/auth/profile')).status()).toBe(200);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);

  await page.getByRole('button', { name: 'Sign out' }).click();
  await expect(page).toHaveURL(/#welcome$/);
  await page.getByRole('link', { name: 'Sign in', exact: true }).click();
  await signIn(page, email, password);
  await expect(page.getByRole('alert')).toHaveText('Email or password is incorrect.');
  await signIn(page, email, replacement);
  await expect(page).toHaveURL(/#home$/);
  expect(await page.evaluate(() => localStorage.length)).toBe(0);
});

test('guest research remains available if session lookup fails', async ({ page }) => {
  await page.route('**/api/auth/session', route => route.abort());
  await page.goto('/#login');
  await expect(page.getByRole('alert')).toContainText('Could not reach the account service');
  await page.getByRole('main').getByRole('link', { name: 'Continue as Guest' }).click();
  await expect(page.getByRole('heading', { name: /Explore PMOS patterns/ })).toBeVisible();
  await expect(page.getByText('81.69%', { exact: true })).toBeVisible();
});
