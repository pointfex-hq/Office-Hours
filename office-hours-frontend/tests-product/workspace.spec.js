import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

async function openSample(page) {
  await page.goto('/');
  await page.getByRole('link', { name: 'Explore the demo' }).click();
  await expect(page.getByRole('heading', { name: 'Welcome, Alex.' })).toBeVisible();
}

test('sign-up, package selection, both guided connections and sign-out', async ({ page }) => {
  await page.goto('/workspace/');
  await expect(page).toHaveURL(/sign-in/);
  await page.goto('/sign-up/?plan=duo');
  await page.getByLabel('Display name').fill('Taylor Swiftwood');
  await page.getByLabel('Demo email').fill('taylor@example.com');
  await page.getByLabel('Sample password', { exact: true }).fill('made-up-password');
  await page.getByRole('button', { name: 'Create demo workspace' }).click();
  await page.getByRole('button', { name: 'Continue with Duo' }).click();
  for (const name of ['Gmail', 'WhatsApp Business']) {
    if (name !== 'Gmail') await page.getByRole('link', { name: 'Connect WhatsApp Business' }).click();
    await page.getByRole('button', { name: 'Continue', exact: true }).click();
    await page.getByRole('button', { name: 'Continue', exact: true }).click();
    await page.getByRole('button', { name: 'Fill sample details' }).click();
    await page.getByRole('button', { name: 'Connect sample channel' }).click();
    await expect(page.getByRole('heading', { name: 'Demo automation is ready' })).toBeVisible();
    await page.getByText('View automation configuration preview').click();
    await expect(page.locator('.configuration-preview')).toContainText(name);
    await expect(page.locator('.configuration-preview')).toContainText('Taylor Swiftwood');
    await page.getByRole('link', { name: 'Manage channels' }).click();
    await expect(page.getByRole('heading', { name, exact: true })).toBeVisible();
  }
  await expect(page.getByText('Connected', { exact: true })).toHaveCount(2);
  const persisted = await page.evaluate(() => localStorage.getItem('office-hours-workspace-v2'));
  expect(persisted).not.toContain('made-up-password');
  expect(persisted).not.toContain('office-hours-demo');
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await expect(page).toHaveURL(/sign-in/);
});

test('edit, approve and inspect the exact reply and receipt', async ({ page }) => {
  await openSample(page);
  await page.getByRole('link', { name: 'Open review inbox' }).click();
  await page.getByRole('radio', { name: 'Accept' }).focus();
  await page.keyboard.press('ArrowRight');
  await expect(page.getByRole('radio', { name: 'Reject' })).toBeChecked();
  await page.getByLabel('time', { exact: true }).fill('Wednesday at 3 pm');
  await page.getByText('Preview reply', { exact: true }).click();
  await expect(page.getByRole('paragraph').filter({ hasText: /I can’t make Wednesday at 3 pm/ })).toBeVisible();
  await page.getByRole('button', { name: 'Save draft' }).click();
  await expect(page.getByRole('status').filter({ hasText: 'Draft saved' })).toBeVisible();
  await page.getByRole('button', { name: 'Approve & send' }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog')).toBeHidden();
  await page.getByRole('button', { name: 'Approve & send' }).click();
  await page.getByRole('button', { name: 'Send demo reply' }).click();
  await expect(page.getByText(/Reply recorded as sent/)).toBeVisible();
  await page.getByRole('link', { name: 'Activity', exact: true }).click();
  await page.getByRole('button', { name: /Reply sent in demo/ }).click();
  await expect(page.getByText('reject', { exact: true })).toBeVisible();
  await expect(page.getByText(/time: Wednesday at 3 pm/)).toBeVisible();
  await expect(page.getByText(/^demo-[a-f\d]+$/)).toBeVisible();
});

test('Autopilot respects channel, pause and expired-window rules while BRR usage increases', async ({ page }) => {
  await openSample(page);
  await page.getByRole('navigation', { name: 'Workspace' }).getByRole('link', { name: 'Channels' }).click();
  await page.getByRole('switch', { name: 'Gmail Autopilot' }).check();
  await expect(page.getByRole('switch', { name: 'WhatsApp Business Autopilot' })).not.toBeChecked();
  await page.goto('/workspace/preview/');
  await page.getByRole('button', { name: 'Simulate incoming message' }).click();
  await expect(page.getByText('Autopilot recorded a demo reply.')).toBeVisible();
  await expect(page.getByText('1 demo token', { exact: true })).toBeAttached();
  await page.getByRole('button', { name: 'Pause sending' }).focus();
  await page.keyboard.press('Enter');
  await expect(page.getByText(/Sending is paused for all channels/)).toBeVisible();
  await page.getByRole('button', { name: 'Simulate incoming message' }).click();
  await expect(page.getByText('Sample added to review.')).toBeVisible();
  await page.getByRole('button', { name: 'Resume sending' }).click();
  await page.getByLabel('Channel', { exact: true }).selectOption('whatsapp');
  await page.getByLabel('Sample scenario').selectOption('expired');
  await page.getByRole('button', { name: 'Simulate incoming message' }).click();
  await page.getByRole('link', { name: 'Open sample message' }).click();
  await expect(page.getByRole('button', { name: 'Approve & send' })).toBeDisabled();
  await page.getByRole('button', { name: 'Hand off', exact: true }).click();
  await expect(page.getByRole('status').filter({ hasText: 'Message handed off' })).toBeVisible();
});

test('knowledge is publishable and persists after reload', async ({ page }) => {
  await openSample(page);
  await page.getByRole('link', { name: 'Knowledge', exact: true }).click();
  await page.getByRole('button', { name: 'New note' }).click();
  await page.getByLabel('Title', { exact: true }).fill('Office hours');
  await page.getByLabel('Information').fill('Open for appointments after 2 pm.');
  await page.getByRole('button', { name: 'Publish note' }).focus();
  await page.keyboard.press('Enter');
  await expect(page.getByText('Knowledge note published.')).toBeVisible();
  await page.reload();
  await expect(page.getByText('Office hours', { exact: true })).toBeVisible();
});

test('missing delivery receipt prevents resend and revoked access offers reconnection', async ({ page }) => {
  await openSample(page);
  await page.goto('/workspace/preview/');
  await page.getByLabel('Sample scenario').selectOption('unknown');
  await page.getByRole('button', { name: 'Simulate incoming message' }).click();
  await page.getByRole('link', { name: 'Open sample message' }).click();
  await page.getByRole('button', { name: 'Approve & send' }).click();
  await page.getByRole('button', { name: 'Send demo reply' }).click();
  await expect(page.getByText(/Check the original conversation to confirm delivery/)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Approve & send' })).toHaveCount(0);
  await page.goto('/workspace/preview/');
  await page.getByRole('button', { name: 'Simulate revoked access' }).click();
  await page.getByRole('link', { name: 'Reconnect sample channel' }).click();
  await expect(page.getByRole('heading', { name: 'Connect a channel', exact: true })).toBeVisible();
});

test('saved exception and knowledge settings apply to samples without duplicating events', async ({ page }) => {
  await openSample(page);
  await page.getByRole('navigation', { name: 'Workspace' }).getByRole('link', { name: 'Channels' }).click();
  await page.getByRole('switch', { name: 'Gmail Autopilot' }).check();
  await page.getByRole('link', { name: 'AI behavior', exact: true }).click();
  await page.getByLabel('Exceptions').fill('special handling');
  await page.getByRole('button', { name: 'Save behavior' }).click();
  await page.getByRole('link', { name: 'Try reply preview' }).click();
  await page.getByLabel('Sample scenario').selectOption('phrase');
  await page.getByLabel('Knowledge note for the Neutral draft').selectOption({ label: 'Assignment Submission Format' });
  await page.getByRole('button', { name: 'Simulate incoming message' }).click();
  await expect(page.getByText(/Matches an exception phrase/)).toBeVisible();
  await page.getByRole('button', { name: 'Replay sample event' }).click();
  await expect(page.getByText(/This sample was already processed/)).toBeVisible();
  await expect(page.getByText('1 demo token', { exact: true })).toBeAttached();
  await page.getByRole('link', { name: 'Open sample message' }).click();
  await page.getByRole('radio', { name: 'Neutral' }).check();
  await expect(page.getByRole('textbox', { name: 'reference', exact: true })).toHaveValue(/single PDF/);
});

for (const width of [360, 1440]) {
  test(`accessibility and reflow at ${width}px`, async ({ page }) => {
    const errors = [];
    page.on('pageerror', (error) => errors.push(error.message));
    await page.setViewportSize({ width, height: 1020 });
    await page.goto('/');
    const check = async () => {
      await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
      const result = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa']).analyze();
      expect(result.violations.map(({ id, nodes }) => ({ id, elements: nodes.map(({ target }) => target) }))).toEqual([]);
    };
    await page.getByRole('radio', { name: 'Neutral' }).click();
    await expect(page.getByText(/check my calendar/)).toBeVisible();
    await check();
    await page.getByRole('link', { name: 'Explore the demo' }).click();
    await expect(page.getByRole('heading', { name: 'Welcome, Alex.' })).toBeVisible();
    await check();
    await page.getByRole('link', { name: 'Open review inbox' }).click();
    if (width === 360) await page.getByRole('button', { name: /Could we move Thursday/ }).click();
    await expect(page.getByRole('heading', { name: /Could we move Thursday/ })).toBeVisible();
    await check();
    await page.getByRole('button', { name: 'Switch to dark theme' }).click();
    await check();
    expect(errors).toEqual([]);
  });
}
