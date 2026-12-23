import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

const ROUTES = [
  "/#/desk",
  "/#/letters",
  "/#/knowledge",
  "/#/voice",
  "/#/preview",
  "/#/channels",
  "/#/outcomes",
  "/#/settings"
];

test.describe("Accessibility (axe-core WCAG 2.2 AA)", () => {
  test("sign-in page passes axe in light and dark", async ({ page }) => {
    for (const theme of ["light", "dark"]) {
      await page.goto("/#/signin");
      await page.evaluate((t) => {
        localStorage.setItem("office_hours_theme", t);
        document.documentElement.setAttribute("data-theme", t);
      }, theme);
      await page.waitForTimeout(250);
      const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
      expect(results.violations, `Violations on /#/signin (${theme})`).toEqual([]);
    }
  });

  for (const theme of ["light", "dark"]) {
    test(`all authenticated routes pass axe in ${theme} theme`, async ({ page }) => {
      await page.goto("/#/signin");
      await page.fill("#signin-password", "officehours2026");
      await page.click("#signin-submit");
      await expect(page).toHaveURL(/#\/desk/);

      await page.evaluate((t) => {
        localStorage.setItem("office_hours_theme", t);
        document.documentElement.setAttribute("data-theme", t);
      }, theme);

      for (const route of ROUTES) {
        await page.goto(route);
        await page.waitForSelector(".page-header h1");
        await page.waitForSelector('[aria-busy="true"]', { state: "detached" }).catch(() => {});
        await page.waitForTimeout(100);
        const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
        expect(results.violations, `Violations on ${route} (${theme})`).toEqual([]);
      }
    });
  }
});
