const { test, expect } = require("@playwright/test");

test("citizen report, officer assignment and citizen timeline", async ({
  browser,
  baseURL,
}) => {
  const citizen = await browser.newPage({ baseURL });
  const officer = await browser.newPage({ baseURL });
  async function login(page, email) {
    await page.goto("/login");
    await page.getByLabel("Email", { exact: true }).fill(email);
    await page
      .getByLabel("Password", { exact: true })
      .fill(process.env.DEMO_PASSWORD || "JanSetuDemo!2026");
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
    await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
  }
  try {
    await login(citizen, "citizen@jansetu.demo");
    await citizen.goto("/citizen/report-issue?category=Roads%20and%20potholes");
    await expect(citizen.getByLabel("Category")).toHaveValue(
      "Roads and potholes",
    );
    const title = "Fictional road repair " + Date.now();
    await citizen.getByLabel("Complaint title").fill(title);
    await citizen
      .getByLabel("Description", { exact: true })
      .fill("Damaged road near the fictional testing junction.");
    await citizen.getByRole("button", { name: "Submit complaint" }).click();
    const tracking = citizen.getByRole("link", { name: /JS-/ });
    await tracking.click();
    await expect(citizen).toHaveURL(/\/citizen\/complaints\/[^/]+$/);
    const url = citizen.url();
    await login(officer, "officer@jansetu.demo");
    await officer.getByLabel("Search complaints").fill(title);
    await officer.getByRole("button", { name: "Apply filters" }).click();
    await officer.getByRole("link", { name: title }).click();
    await officer.getByRole("button", { name: "Assign complaint" }).click();
    await expect(officer.getByText("Assignment saved.")).toBeVisible();
    await citizen.goto(url);
    await expect(
      citizen.getByText("Department assignment updated."),
    ).toBeVisible();
    for (const status of ["IN PROGRESS","RESOLVED"]) {
      await officer.getByLabel("Next status").selectOption(status);
      await officer.getByRole("button",{name:"Save status"}).click();
      await expect(officer.locator(".timeline b").last()).toHaveText(status);
    }
    await citizen.reload();
    await citizen.getByLabel("Stars").selectOption("4");
    await citizen.getByLabel("Comment",{exact:true}).fill("Fictional repair feedback");
    await citizen.getByRole("button",{name:"Save feedback"}).click();
    await expect(citizen.getByText("Feedback saved.")).toBeVisible();
    await citizen.getByLabel("Reason",{exact:true}).fill("Fictional issue returned");
    await citizen.getByRole("button",{name:"Reopen complaint"}).click();
    await expect(citizen.locator(".timeline b").last()).toHaveText("REOPENED");
  } finally {
    await citizen.close();
    await officer.close();
  }
});
