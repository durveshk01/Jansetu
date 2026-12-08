const { defineConfig } = require("@playwright/test");
const { live } = require("./accounts.cjs");
module.exports = defineConfig({
  testDir: "./tests",
  workers: 1,
  timeout: live ? 240000 : 45000,
  expect: { timeout: live ? 45000 : 10000 },
  use: {
    baseURL: process.env.WEB_URL || "http://localhost:3000",
    launchOptions: process.env.CHROME_PATH
      ? { executablePath: process.env.CHROME_PATH }
      : {},
    trace: live ? "off" : "retain-on-failure",
  },
});
