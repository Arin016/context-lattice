import assert from "node:assert/strict";
import test from "node:test";

async function render(path = "/") {
  const workerUrl = new URL("../dist/server/index.js", import.meta.url);
  workerUrl.searchParams.set("test", `${process.pid}-${Date.now()}`);
  const { default: worker } = await import(workerUrl.href);

  return worker.fetch(
    new Request(`https://context-lattice.example${path}`, {
      headers: { accept: "text/html" },
    }),
    {
      ASSETS: {
        fetch: async () => new Response("Not found", { status: 404 }),
      },
    },
    {
      waitUntil() {},
      passThroughOnException() {},
    },
  );
}

test("server-renders the Context Lattice product page", async () => {
  const response = await render();
  assert.equal(response.status, 200);
  assert.match(response.headers.get("content-type") ?? "", /^text\/html\b/i);

  const html = await response.text();
  assert.match(html, /<title>Context Lattice — Source-verifiable memory for AI<\/title>/i);
  assert.match(html, /Context that lasts\./);
  assert.match(html, /Evidence that holds\./);
  assert.match(html, /Performance you can reproduce\./);
  assert.match(html, /pip install context-lattice/);
  assert.match(html, /github\.com\/Arin016\/context-lattice/);
  assert.match(html, /og:image/);
  assert.doesNotMatch(html, /codex-preview|SkeletonPreview|Your site is taking shape/);
});

test("server-renders every publication route", async () => {
  const routes = [
    ["/engineering", /Building memory systems that can show their work\./],
    ["/research", /Research &amp;/],
    ["/security", /Conversation history is sensitive infrastructure\./],
    ["/docs", /Get from export to verified retrieval\./],
  ];

  for (const [path, expected] of routes) {
    const response = await render(path);
    assert.equal(response.status, 200, path);
    assert.match(await response.text(), expected, path);
  }
});
