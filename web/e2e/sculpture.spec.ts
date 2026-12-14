import { expect, test, type Page } from '@playwright/test';

async function expectStill(page: Page) {
  const figure = page.getByRole('figure');
  await expect(figure).toBeVisible();
  await expect(figure.getByRole('button')).toHaveCount(0);
  const available = await figure.evaluate(async element => {
    const style = getComputedStyle(element, '::before');
    if (style.display === 'none' || !style.backgroundImage.includes('weave.webp')) return false;
    const still = new Image();
    still.src = '/weave.webp';
    await still.decode();
    return still.naturalWidth > 0;
  });
  expect(available).toBe(true);
}

test('the real sculpture pauses, reacts to drag and reset, then respects reduced motion', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  test.skip(!await page.evaluate(() => !!document.createElement('canvas').getContext('webgl2')), 'WebGL 2 unavailable');
  // Count actual drawing commands, including manual redraws while automatic motion is paused.
  await page.addInitScript(() => {
    const gl = WebGL2RenderingContext.prototype;
    const draw = gl.drawElements;
    let draws = 0;
    Object.defineProperty(window, 'sculptureDraws', { get: () => draws });
    gl.drawElements = function (...args) {
      draws++;
      draw.apply(this, args);
    };
  });
  const draws = () => page.evaluate(() => Reflect.get(window, 'sculptureDraws') as number);
  await page.goto('/');
  await expect.poll(draws).toBeGreaterThan(1);
  await page.getByRole('button', { name: 'Pause rotation' }).press('Enter');
  const resume = page.getByRole('button', { name: 'Resume rotation' });
  await expect(resume).toBeVisible();
  const stopped = await draws();
  await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  expect(await draws()).toBe(stopped);
  const canvas = page.locator('figure canvas');
  await canvas.dragTo(canvas, { sourcePosition: { x: 150, y: 150 }, targetPosition: { x: 210, y: 190 } });
  await expect.poll(draws).toBeGreaterThan(stopped);
  const dragged = await draws();
  await page.getByRole('button', { name: 'Reset orientation' }).click();
  await expect.poll(draws).toBeGreaterThan(dragged);
  const reset = await draws();
  await resume.click();
  await expect.poll(draws).toBeGreaterThan(reset);
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await expectStill(page);
});

test('a browser without WebGL can use the static landing page and enter as a guest', async ({ page }) => {
  await page.addInitScript(() => {
    HTMLCanvasElement.prototype.getContext = new Proxy(HTMLCanvasElement.prototype.getContext, {
      apply(getContext, canvas, args) {
        return args[0].startsWith('webgl') ? null : Reflect.apply(getContext, canvas, args);
      },
    });
  });
  await page.goto('/');
  await expectStill(page);
  await page.getByRole('link', { name: 'Explore Qureva AI' }).click();
  await expect(page).toHaveURL(/#home$/);
});

test('reduced motion starts with the still and mobile menu supports keyboard navigation', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  await expectStill(page);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  const open = page.getByRole('button', { name: 'Open menu' });
  await open.press('Enter');
  const menu = page.getByRole('navigation', { name: 'Welcome navigation' });
  await expect(menu.getByRole('link').first()).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(open).toBeFocused();
  await page.keyboard.press('Enter');
  await page.keyboard.press('Tab');
  await expect(menu.getByRole('link', { name: 'Assessment' })).toBeFocused();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/#assessment$/);
});
