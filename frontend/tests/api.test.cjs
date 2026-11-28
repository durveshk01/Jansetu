const { test, beforeEach } = require("node:test");
const assert = require("node:assert/strict");
process.env.NEXT_PUBLIC_API_URL = "https://test.invalid/";
const { request, post, ApiError } = require("../lib/api.ts");
beforeEach(() => {
  global.window = { localStorage: { getItem: () => null } };
});
test("posts JSON and attaches the current token", async () => {
  window.localStorage.getItem = () => "test";
  global.fetch = async (url, init) => {
    assert.equal(url, "https://test.invalid/issue");
    assert.equal(init.headers.get("Authorization"), "Bearer test");
    assert.equal(init.headers.get("Content-Type"), "application/json");
    assert.equal(init.body, '{"a":1}');
    return Response.json({ saved: true });
  };
  assert.deepEqual(await post("/issue", { a: 1 }), { saved: true });
});
test("validation details are readable", async () => {
  global.fetch = async () =>
    Response.json({ detail: [{ msg: "Missing field" }] }, { status: 422 });
  await assert.rejects(
    request("/issue"),
    (e) =>
      e instanceof ApiError &&
      e.status === 422 &&
      e.message === "Missing field",
  );
});
test("uploads preserve the multipart boundary and support empty responses", async () => {
  global.fetch = async (_, init) => {
    assert.equal(init.headers.has("Content-Type"), false);
    return new Response(null, { status: 204 });
  };
  assert.equal(
    await request("/upload", { method: "POST", body: new FormData() }),
    undefined,
  );
});
test("network and abort failures remain distinguishable", async () => {
  global.fetch = async () => {
    throw new Error("connection");
  };
  await assert.rejects(request("/x"), (e) => e.status === 0);
  const signal = AbortSignal.abort();
  await assert.rejects(request("/x", { signal }), /connection/);
});
