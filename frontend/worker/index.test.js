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

// ---------------------------------------------------------------- /api proxy

function proxyEnv({ secret = "s3cret", fail = false, status = 200 } = {}) {
  const calls = [];
  globalThis.fetch = async (url, init) => {
    if (fail) throw new TypeError("network down");
    const body = init.body ? await new Response(init.body).text() : null;
    calls.push({ url: String(url), method: init.method, headers: new Headers(init.headers), body });
    return new Response(JSON.stringify({ ok: true }), {
      status,
      headers: { "content-type": "application/json", "access-control-allow-origin": "https://nivaya.xyz" },
    });
  };
  const e = { API_URL: "https://api.example/", ASSETS: { fetch: async () => new Response("asset") } };
  if (secret) e.PROXY_SECRET = secret;
  return { calls, env: e };
}

function apiRequest(path, init = {}, country = "IN") {
  const req = new Request(`https://nivaya.xyz${path}`, init);
  if (country) Object.defineProperty(req, "cf", { value: { country } });
  return req;
}

test("api requests are proxied with the visitor's IP and country, signed", async () => {
  const { env: e, calls } = proxyEnv();
  const res = await worker.fetch(
    apiRequest("/api/analyze?x=1", {
      method: "POST",
      body: JSON.stringify({ idea: "hello" }),
      headers: {
        "content-type": "application/json",
        authorization: "Bearer abc",
        "cf-connecting-ip": "203.0.113.7",
        // Spoof attempts from the browser are replaced:
        "x-client-ip": "1.2.3.4",
        "x-client-country": "US",
        "x-proxy-secret": "guess",
        "x-forwarded-for": "9.9.9.9",
      },
    }),
    e,
    {}
  );
  assert.equal(res.status, 200);
  assert.equal(res.headers.get("x-nivaya-proxy"), "1");
  assert.deepEqual(await res.json(), { ok: true });
  const [c] = calls;
  assert.equal(c.url, "https://api.example/api/analyze?x=1");
  assert.equal(c.method, "POST");
  assert.equal(c.body, '{"idea":"hello"}');
  assert.equal(c.headers.get("authorization"), "Bearer abc");
  assert.equal(c.headers.get("x-proxy-secret"), "s3cret");
  assert.equal(c.headers.get("x-client-ip"), "203.0.113.7");
  assert.equal(c.headers.get("x-client-country"), "IN");
  assert.equal(c.headers.get("x-forwarded-for"), null);
});

test("without a secret the worker still proxies but sends no client headers", async () => {
  const { env: e, calls } = proxyEnv({ secret: "" });
  await worker.fetch(
    apiRequest("/api/explore", { headers: { "cf-connecting-ip": "203.0.113.7", "x-client-ip": "1.2.3.4" } }),
    e,
    {}
  );
  const [c] = calls;
  assert.equal(c.method, "GET");
  assert.equal(c.body, null);
  assert.equal(c.headers.get("x-client-ip"), null);
  assert.equal(c.headers.get("x-proxy-secret"), null);
});

test("api errors pass through and an unreachable backend gives a JSON 502", async () => {
  const { env: e } = proxyEnv({ status: 429 });
  assert.equal((await worker.fetch(apiRequest("/api/analyze", { method: "POST", body: "{}" }), e, {})).status, 429);
  const down = proxyEnv({ fail: true });
  const res = await worker.fetch(apiRequest("/api/health"), down.env, {});
  assert.equal(res.status, 502);
  assert.match((await res.json()).error, /waking up/);
});
