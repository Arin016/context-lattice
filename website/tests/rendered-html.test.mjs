import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

async function rendered(path = "/") {
  const relative = path === "/" ? "index.html" : `${path.slice(1)}/index.html`;
  return readFile(new URL(`../out/${relative}`, import.meta.url), "utf8");
}

test("exports the Context Lattice product page", async () => {
  const html = await rendered();
  assert.match(html, /<title>Context Lattice — Source-verifiable memory for AI<\/title>/i);
  assert.match(html, /Context that lasts\./);
  assert.match(html, /Evidence that holds\./);
  assert.match(html, /Performance you can reproduce\./);
  assert.match(html, /pip install context-lattice/);
  assert.match(html, /github\.com\/Arin016\/context-lattice/);
  assert.match(html, /og:image/);
  assert.doesNotMatch(html, /codex-preview|SkeletonPreview|Your site is taking shape/);
});

test("exports every publication route with shared header links", async () => {
  const routes = [
    ["/engineering", /Building memory systems that can show their work\./],
    ["/research", /Research &amp;/],
    ["/security", /Conversation history is sensitive infrastructure\./],
    ["/docs", /Get from export to verified retrieval\./],
  ];

  for (const [path, expected] of routes) {
    const html = await rendered(path);
    assert.match(html, expected, path);
    assert.match(html, /href="\/engineering\/"/, path);
    assert.match(html, /href="\/research\/"/, path);
    assert.match(html, /href="\/security\/"/, path);
    assert.match(html, /href="\/docs\/"/, path);
    assert.match(html, /Documentation/, path);
  }
});
