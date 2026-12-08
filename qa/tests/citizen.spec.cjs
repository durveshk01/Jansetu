const { test, expect } = require("@playwright/test");
const { account } = require("../accounts.cjs");

test("citizen report, officer assignment and citizen timeline", async ({
  browser,
  baseURL,
}) => {
  const citizen = await browser.newPage({ baseURL });
  const officer = await browser.newPage({ baseURL });
  const errors = [];
  const writes = [];
  for (const page of [citizen, officer]) {
    page.on("pageerror", (err) => errors.push(err.message));
    page.on("response", (response) => {
      const url = new URL(response.url());
      if (
        response.request().method() === "POST" &&
        url.pathname.startsWith("/api/")
      )
        writes.push([url.pathname.split("/").pop(), response.status()]);
    });
    page.on("requestfailed", (request) => {
      const url = new URL(request.url());
      if (request.method() === "POST" && url.pathname.startsWith("/api/"))
        writes.push([
          url.pathname.split("/").pop(),
          request.failure()?.errorText,
        ]);
    });
    page.on("console", (msg) => {
      if (msg.type() === "error") errors.push(msg.text());
    });
  }
  async function login(page, role) {
    await page.bringToFront();
    const { email, password } = account(role);
    await page.goto("/login");
    await page.getByLabel("Email", { exact: true }).fill(email);
    await page.getByLabel("Password", { exact: true }).fill(password);
    const [loginResponse] = await Promise.all([
      page.waitForResponse(
        (response) =>
          new URL(response.url()).pathname === "/api/auth/login" &&
          response.request().method() === "POST",
      ),
      page.getByRole("button", { name: "Sign in", exact: true }).click(),
    ]);
    expect(loginResponse.status()).toBe(200);
    await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
  }
  try {
    await login(citizen, "citizen");
    await citizen.goto("/citizen/report-issue?category=Roads%20and%20potholes");
    await expect(citizen.getByLabel("Category")).toHaveValue(
      "Roads and potholes",
    );
    const title = "Fictional road repair " + Date.now();
    await citizen.getByLabel("Complaint title").fill(title);
    await citizen
      .getByLabel("Description", { exact: true })
      .fill("Damaged road near the fictional testing junction.");
    const png = Buffer.from(
      "iVBORw0KGgoAAAANSUhEUgAAAAwAAAAICAIAAABChommAAAAE0lEQVR4nGNkaGAgCJgIKxnuigCdaACQGOg/YgAAAABJRU5ErkJggg==",
      "base64",
    );
    await citizen
      .getByRole("button", { name: "Check routing and similar reports" })
      .click();
    await expect(
      citizen.getByText("Routing assistance", { exact: true }),
    ).toBeVisible();
    await citizen.getByLabel("Evidence (optional)").setInputFiles({
      name: "junction.png",
      mimeType: "image/png",
      buffer: png,
    });
    await citizen.getByRole("button", { name: "Submit complaint" }).click();
    const tracking = citizen.getByRole("link", { name: /JS-/ });
    await tracking.click();
    await expect(citizen).toHaveURL(/\/citizen\/complaints\/[^/]+$/);
    const url = citizen.url();
    await login(officer, "officer");
    await officer.getByLabel("Search complaints").fill(title);
    await officer.getByRole("button", { name: "Apply filters" }).click();
    await officer.getByRole("link", { name: title }).click();
    await officer.getByRole("button", { name: "junction.png" }).click();
    await expect(
      officer.getByRole("link", { name: "Download junction.png" }),
    ).toBeVisible();
    await officer
      .getByLabel("Staff-only note")
      .fill("Internal repair coordination");
    await officer.getByRole("button", { name: "Add comment" }).click();
    await expect(officer.getByText("Internal comment added.")).toBeVisible();
    await officer.getByRole("button", { name: "Assign complaint" }).click();
    await expect(officer.getByText("Assignment saved.")).toBeVisible();
    await citizen.bringToFront();
    await citizen.goto(url);
    await expect(
      citizen.getByText("Department assignment updated."),
    ).toBeVisible();
    await officer.bringToFront();
    for (const status of ["IN PROGRESS", "RESOLVED"]) {
      await officer.getByLabel("Next status").selectOption(status);
      await officer
        .getByLabel("Public note")
        .fill(
          status === "RESOLVED"
            ? "Surface repaired and inspected."
            : "Repair crew is on site.",
        );
      await officer.getByRole("button", { name: "Save status" }).click();
      await expect(officer.locator(".timeline b").last()).toHaveText(status);
    }
    await citizen.bringToFront();
    await citizen.reload();
    await expect(
      citizen.getByText("Surface repaired and inspected."),
    ).toBeVisible();
    await expect(citizen.getByText("Internal repair coordination")).toHaveCount(
      0,
    );
    await citizen.getByLabel("Stars").selectOption("4");
    await citizen
      .getByLabel("Comment", { exact: true })
      .fill("Fictional repair feedback");
    await citizen.getByRole("button", { name: "Save feedback" }).click();
    await expect(citizen.getByText("Feedback saved.")).toBeVisible();
    await citizen
      .getByLabel("Reason", { exact: true })
      .fill("Fictional issue returned");
    await citizen.getByRole("button", { name: "Reopen complaint" }).click();
    await expect(citizen.locator(".timeline b").last()).toHaveText("REOPENED");
    await citizen.goto("/citizen/notifications");
    await expect(
      citizen.getByRole("heading", { name: "Reopened", exact: true }).first(),
    ).toBeVisible();
    expect(errors).toEqual([]);
  } catch (error) {
    console.error("Case workflow HTTP write results", writes);
    throw error;
  } finally {
    await citizen.close();
    await officer.close();
  }
});
