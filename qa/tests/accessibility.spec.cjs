const { test, expect } = require("@playwright/test");
const { AxeBuilder } = require("@axe-core/playwright");

test("public pages and account forms meet automated WCAG A and AA checks", async ({ page }) => {
  test.slow();
  for (const path of ["/", "/register", "/login", "/transparency"]) {
    await page.goto(path);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    if (path === "/transparency")
      await expect(page.getByText("Median resolution", { exact: true })).toBeVisible();
    await page.evaluate(() => document.fonts.ready);
    const result = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
      .analyze();
    const failures = result.violations.map(({ id, nodes }) => ({
      rule: id, elements: nodes.map((node) => node.target),
    }));
    expect.soft(failures, path).toEqual([]);
  }
});
