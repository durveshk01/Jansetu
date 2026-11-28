const { test, expect } = require("@playwright/test");
const path = require("node:path");
test("desktop and mobile layout, keyboard and navigation", async ({ page }) => {
  for (const width of [1366, 390]) {
    await page.setViewportSize({ width, height: width === 390 ? 844 : 900 });
    await page.goto("/");
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await page.evaluate(() => document.fonts.ready);
    await expect
      .poll(() => page.evaluate(() => document.documentElement.scrollWidth))
      .toBeLessThanOrEqual(width);
    if (process.env.SAVE_SCREENSHOTS)
      await page.screenshot({
        path: path.join(
          process.env.SAVE_SCREENSHOTS,
          width === 390 ? "mobile.png" : "desktop.png",
        ),
      });
    if (width === 390) {
      await page.getByRole("button", { name: "Open navigation menu" }).click();
      await page.keyboard.press("Escape");
      await expect(
        page.getByRole("button", { name: "Open navigation menu" }),
      ).toBeFocused();
      await page.getByRole("button", { name: "Open navigation menu" }).click();
      await page
        .getByRole("navigation", { name: "Main navigation" })
        .getByRole("link", { name: "Services", exact: true })
        .click();
      await expect(
        page.getByRole("heading", { name: "Citizen services" }),
      ).toBeVisible();
    }
  }
});
