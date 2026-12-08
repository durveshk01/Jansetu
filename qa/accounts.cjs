const { randomBytes } = require("node:crypto");

const live = process.env.JANSETU_QA_LIVE === "1";

function account(role) {
  if (!live) {
    return {
      email: role + "@jansetu.demo",
      password: process.env.DEMO_PASSWORD || "JanSetuDemo!2026",
    };
  }
  const key = "JANSETU_QA_" + role.toUpperCase();
  const email = process.env[key + "_EMAIL"];
  const password = process.env[key + "_PASSWORD"];
  if (!email || !password)
    throw new Error("Missing verification account for " + role);
  return { email, password };
}

function newCitizen() {
  if (live) return account("registration");
  return {
    email: "qa-" + randomBytes(10).toString("hex") + "@example.org",
    password: randomBytes(24).toString("base64url"),
  };
}

module.exports = { account, newCitizen, live };
