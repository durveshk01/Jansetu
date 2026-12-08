const { test, expect } = require("@playwright/test");
const { createHash } = require("node:crypto");
const { account, newCitizen, live } = require("../accounts.cjs");

test("register, manage profile, sign out, and inspect departmental performance as administrator", async ({
  page,
}) => {
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/register");
  const registered = newCitizen();
  await page.getByLabel("Email", { exact: true }).fill(registered.email);
  await page.getByLabel("Full name").fill("Fictional QA citizen");
  await page.getByLabel("Password", { exact: true }).fill(registered.password);
  await page.getByRole("button", { name: "Create an account" }).click();
  await expect(
    page.getByRole("heading", { name: "Citizen dashboard" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Profile", exact: true }).click();
  await page.getByLabel("City", { exact: true }).fill("Pune");
  await page.getByRole("button", { name: "Save profile" }).click();
  await expect(page.getByRole("status")).toContainText("Profile saved.");
  await page.reload();
  await expect(page.getByLabel("City", { exact: true })).toHaveValue("Pune");
  await page
    .getByLabel("Current password", { exact: true })
    .fill(registered.password);
  await page
    .getByLabel("New password", { exact: true })
    .fill(createHash("sha256").update(registered.password).digest("hex"));
  await page.getByRole("button", { name: "Save password" }).click();
  await expect(
    page.getByText("Password changed. Other sessions have ended."),
  ).toBeVisible();
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByText("Sign in to continue.")).toBeVisible();
  await page.goto("/login");
  const admin = account("admin");
  await page.getByLabel("Email", { exact: true }).fill(admin.email);
  await page.getByLabel("Password", { exact: true }).fill(admin.password);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Department performance" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Escalation history" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Officer workload" }),
  ).toBeVisible();
  await page.goto("/transparency");
  await expect(
    page.getByText("Median resolution", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText("Demonstration data", { exact: true }),
  ).toHaveCount(live ? 0 : 1);
  expect(errors).toEqual([]);
});
