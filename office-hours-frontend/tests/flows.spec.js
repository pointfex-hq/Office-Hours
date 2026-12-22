import { test, expect } from "@playwright/test";

async function signIn(page) {
  await page.goto("/#/signin");
  await page.fill("#signin-password", "officehours2026");
  await page.click("#signin-submit");
  await expect(page).toHaveURL(/#\/desk/);
}

test.describe("Office Hours Frontend Flows", () => {
  test("sign-in guard redirects signed-out user and sign-out clears session", async ({ page }) => {
    await page.goto("/#/letters");
    await expect(page).toHaveURL(/#\/signin/);

    await signIn(page);
    await expect(page.locator("h1")).toContainText("Correspondence Desk");

    await page.click("#signout-btn");
    await expect(page).toHaveURL(/#\/signin/);
  });

  test("review flow: edit invalidates approval, approve exact revision, dismiss, and takeover", async ({ page }) => {
    await signIn(page);
    await page.goto("/#/letters");

    // Open approved letter msg_12 by switching filter to all
    await page.selectOption("#flt-status", "all");
    await page.click('[data-letter-id="msg_12"]');
    await expect(page.locator("#approve-rev-btn")).toContainText("Approve revision 2");

    // Edit draft -> creates rev 3 and invalidates prior approval
    await page.fill("#draft-editor", "Hi Noah, Friday remote office hours start at 10:00 AM sharp.");
    await page.click("#save-edit-btn");
    await expect(page.locator("#approve-rev-btn")).toContainText("Approve revision 3");

    // Approve exact revision 3
    await page.click("#approve-rev-btn");
    await expect(page.locator(".toast-region")).toContainText("Approved revision 3");

    // Dismiss a held letter
    await page.selectOption("#flt-status", "held");
    await page.click('[data-letter-id="msg_01"]');
    await page.click("#dismiss-btn");
    await page.fill("#dlg-input", "Answered in lecture");
    await page.click("[data-confirm]");
    await expect(page.locator(".toast-region")).toContainText("Letter dismissed");

    // Take over a held letter
    await page.click('[data-letter-id="msg_02"]');
    await page.click("#takeover-btn");
    await page.click("[data-confirm]");
    await expect(page.locator(".toast-region")).toContainText("handed over");
  });

  test("WhatsApp 24-hour window cutoff disables send when expired", async ({ page }) => {
    await signIn(page);
    await page.goto("/#/letters");

    // msg_11 is beyond 24h cutoff
    await page.click('[data-letter-id="msg_11"]');
    await expect(page.locator(".margin-column")).toContainText("Window closed");
    await expect(page.locator("#approve-rev-btn")).toBeDisabled();
  });

  test("Knowledge: publish, replace, and retire a course section", async ({ page }) => {
    await signIn(page);
    await page.goto("/#/knowledge");

    await page.click("#new-section-btn");
    await page.fill("#sec-title", "Lab 4 Partner Rule");
    await page.fill("#sec-body", "Pairs of two are permitted for Lab 4.");
    await page.click("#create-sec-btn");
    await expect(page.locator(".toast-region")).toContainText("Draft section created");

    // Publish
    await page.click("#publish-sec-btn");
    await page.click("[data-confirm]");
    await expect(page.locator(".toast-region")).toContainText("Published");

    // Replace with v2
    await page.fill("#sec-body", "Pairs of two are permitted for Lab 4; submit one archive.");
    await page.click("#replace-sec-btn");
    await page.click("[data-confirm]");
    await expect(page.locator(".toast-region")).toContainText("Replaced with v2");

    // Retire
    await page.click("#retire-sec-btn");
    await page.click("[data-confirm]");
    await expect(page.locator(".toast-region")).toContainText("Retired");
  });

  test("Voice preview on both channels and Channel Preview page", async ({ page }) => {
    await signIn(page);
    await page.goto("/#/voice");

    await page.fill("#v-greeting", "Hello {first_name},");
    await expect(page.locator("#preview-email-text")).toContainText("Hello Maya,");
    await expect(page.locator("#preview-chat-text")).toContainText("Hello Maya —");

    await page.goto("/#/preview");
    await expect(page.locator(".preview-split")).toContainText("EMAIL");
    await expect(page.locator(".preview-split")).toContainText("CHAT");
  });

  test("Channels settings and independent pause", async ({ page }) => {
    await signIn(page);
    await page.goto("/#/channels");

    const gmailPanel = page.locator('[data-ch-panel="gmail"]');
    const waPanel = page.locator('[data-ch-panel="whatsapp"]');

    await gmailPanel.locator('[data-pause="gmail"]').click();
    await page.click("[data-confirm]");
    await expect(gmailPanel).toContainText("PAUSED");
    await expect(waPanel).toContainText("CONNECTED");
  });

  test("Outcomes unknown-delivery reconcile panel has no blind resend", async ({ page }) => {
    await signIn(page);
    await page.goto("/#/outcomes");

    await page.click('[data-reconcile-open="att_03"]');
    await expect(page.locator(".drawer-panel")).toContainText("Do not resend until checked");
    await expect(page.locator("#rec-delivered-btn")).toBeVisible();
    await page.click("#rec-delivered-btn");
    await expect(page.locator(".toast-region")).toContainText("Reconciled as delivered");
  });

  test("360px mobile layout has no horizontal page overflow", async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 740 });
    await signIn(page);

    for (const route of ["#/desk", "#/letters", "#/knowledge", "#/voice", "#/preview", "#/channels", "#/outcomes", "#/settings"]) {
      await page.goto(`/${route}`);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth + 1);
      expect(overflow, `Horizontal overflow on ${route} at 360px`).toBe(false);
    }
  });

  test("keyboard-only navigation works through tabs and global pause", async ({ page }) => {
    await signIn(page);
    await page.locator(".folder-tab").first().focus();
    await page.keyboard.press("ArrowRight");
    await expect(page.locator(".folder-tab").nth(1)).toBeFocused();
    await page.locator("#global-pause-btn").focus();
    await page.keyboard.press("Enter");
    await expect(page.locator('[role="alertdialog"]')).toBeVisible();
    await page.keyboard.press("Escape");
  });
});
