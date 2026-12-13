// Run: node --test worker/
import { test } from "node:test";
import assert from "node:assert/strict";
import worker, { injectMeta, profileMeta } from "./index.js";

const INDEX = `<!doctype html><html><head>
    <title>Nivaya: find a legit place</title>
    <meta name="description" content="Default description" />
    <meta property="og:title" content="Default" />
    <meta property="og:image" content="https://nivaya.xyz/og/default.png" />
  </head><body><div id="root"></div></body></html>`;

const PROFILE = {
  username: "asha_rao",
  full_name: 'Asha "<b>" Rao',
  college: "NIT Warangal",
  branch: "CSE",
  grad_year: 2026,
  counts: { papers: 3, accepted: 2, verified: 1 },
};

test("profileMeta builds title, description and a versioned image", () => {
  const m = profileMeta(PROFILE, "https://nivaya.xyz");
  assert.equal(m.url, "https://nivaya.xyz/u/asha_rao");
  assert.match(m.description, /NIT Warangal · CSE · Class of 2026\. 3 papers, 2 accepted, 1 verified author\./);
  assert.equal(m.image, "https://nivaya.xyz/og/u/asha_rao.png?v=3-2-1");
});

test("injectMeta replaces existing tags, adds missing ones and escapes HTML", () => {
  const html = injectMeta(INDEX, profileMeta(PROFILE, "https://nivaya.xyz"));
  assert.match(html, /<title>Asha &quot;&lt;b&gt;&quot; Rao · Nivaya<\/title>/);
  assert.equal((html.match(/property="og:image"/g) || []).length, 1);
  assert.match(html, /og:image" content="https:\/\/nivaya.xyz\/og\/u\/asha_rao.png\?v=3-2-1"/);
  assert.match(html, /property="og:type" content="profile"/);
  assert.match(html, /<link rel="canonical" href="https:\/\/nivaya.xyz\/u\/asha_rao" \/>\n {2}<\/head>/);
  assert.ok(!html.includes("<b>"));
});

function env(apiStatus, body) {
  const calls = [];
  globalThis.fetch = async (url) => {
    calls.push(String(url));
    return new Response(JSON.stringify(body), { status: apiStatus });
  };
  return {
    calls,
    env: {
      API_URL: "https://api.example/",
      ASSETS: { fetch: async (req) => new Response(INDEX, { headers: { "content-type": "text/html" }, url: req.url }) },
    },
  };
}

test("worker injects tags for a public profile", async () => {
  const { env: e, calls } = env(200, { profile: PROFILE });
  const res = await worker.fetch(new Request("https://nivaya.xyz/u/Asha_Rao"), e, { waitUntil() {} });
  const html = await res.text();
  assert.deepEqual(calls, ["https://api.example/api/profiles/asha_rao"]);
  assert.match(html, /og:url" content="https:\/\/nivaya.xyz\/u\/asha_rao"/);
});

test("worker falls back to the plain page for private or missing profiles", async () => {
  const { env: e } = env(404, { error: "Profile not found." });
  const html = await (await worker.fetch(new Request("https://nivaya.xyz/u/nobody_here"), e, {})).text();
  assert.equal(html, INDEX);
});

test("other paths go straight to assets", async () => {
  const { env: e, calls } = env(200, {});
  const html = await (await worker.fetch(new Request("https://nivaya.xyz/app"), e, {})).text();
  assert.equal(html, INDEX);
  assert.equal(calls.length, 0);
});

test("og images are proxied from the backend", async () => {
  const { env: e, calls } = env(200, {});
  const res = await worker.fetch(new Request("https://nivaya.xyz/og/u/asha_rao.png?v=1"), e, { waitUntil() {} });
  assert.equal(res.headers.get("content-type"), "image/png");
  assert.deepEqual(calls, ["https://api.example/api/og/u/asha_rao.png"]);
  await worker.fetch(new Request("https://nivaya.xyz/og/default.png"), e, { waitUntil() {} });
  assert.equal(calls[1], "https://api.example/api/og/default.png");
});
