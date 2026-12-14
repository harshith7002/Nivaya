// Cloudflare Worker in front of the static site.
//
// Link-preview crawlers (LinkedIn, WhatsApp, X) don't run JavaScript, so for /u/<username> we put the
// profile's Open Graph tags into index.html here. /og/* proxies the PNG from the backend and caches it at
// the edge, so previews still load while the Render free instance is asleep.
// /api/* is proxied to the backend, so the site calls its own origin (no CORS) and the backend learns the
// visitor's country and IP from Cloudflare. Everything else is served from ./dist (wrangler.jsonc).

const PROFILE_RE = /^\/u\/([a-z0-9_]{3,30})\/?$/i;
const OG_RE = /^\/og\/(u\/[a-z0-9_]{3,30}|default)\.png$/i;
const API_TIMEOUT_MS = 2500;

export function escapeHtml(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function profileMeta(profile, origin) {
  const url = `${origin}/u/${profile.username}`;
  const name = profile.full_name || profile.username;
  const bits = [profile.college, profile.branch, profile.grad_year && `Class of ${profile.grad_year}`].filter(Boolean);
  const c = profile.counts || { papers: 0, accepted: 0, verified: 0 };
  const counts = [`${c.papers} paper${c.papers === 1 ? "" : "s"}`];
  if (c.accepted) counts.push(`${c.accepted} accepted`);
  if (c.verified) counts.push(`${c.verified} verified author`);
  return {
    title: `${name} · Nivaya`,
    description: [bits.join(" · "), counts.join(", ")].filter(Boolean).join(". ") + ".",
    url,
    // ?v= changes when the counts do, so LinkedIn's image cache refreshes after new papers.
    image: `${origin}/og/u/${profile.username}.png?v=${c.papers}-${c.accepted}-${c.verified}`,
    type: "profile",
  };
}

const TAGS = [
  ["name", "description", "description"],
  ["property", "og:title", "title"],
  ["property", "og:description", "description"],
  ["property", "og:url", "url"],
  ["property", "og:image", "image"],
  ["property", "og:type", "type"],
  ["name", "twitter:title", "title"],
  ["name", "twitter:description", "description"],
  ["name", "twitter:image", "image"],
];

/** Replace <title> and the tags above in index.html (adding any that are missing). */
export function injectMeta(html, meta) {
  let out = html.replace(/<title>[\s\S]*?<\/title>/i, `<title>${escapeHtml(meta.title)}</title>`);
  const added = [];
  for (const [attr, key, field] of TAGS) {
    const tag = `<meta ${attr}="${key}" content="${escapeHtml(meta[field])}" />`;
    const re = new RegExp(`<meta\\s+${attr}="${key.replace(/[:.]/g, "\\$&")}"[^>]*>`, "i");
    if (re.test(out)) out = out.replace(re, tag);
    else added.push(tag);
  }
  added.push(`<link rel="canonical" href="${escapeHtml(meta.url)}" />`);
  return out.replace(/<\/head>/i, `    ${added.join("\n    ")}\n  </head>`);
}

async function fetchProfile(api, username) {
  try {
    const res = await fetch(`${api}/api/profiles/${username}`, {
      headers: { Accept: "application/json" },
      signal: AbortSignal.timeout(API_TIMEOUT_MS),
    });
    if (!res.ok) return null;
    return (await res.json()).profile || null;
  } catch {
    return null; // backend asleep or down: serve the page with the default tags
  }
}

async function profilePage(request, env, username) {
  const url = new URL(request.url);
  const page = await env.ASSETS.fetch(new Request(new URL("/", url), request));
  const profile = env.API_URL ? await fetchProfile(env.API_URL.replace(/\/$/, ""), username.toLowerCase()) : null;
  if (!profile) return page;
  const html = injectMeta(await page.text(), profileMeta(profile, url.origin));
  const headers = new Headers(page.headers);
  headers.delete("content-length");
  headers.set("content-type", "text/html; charset=utf-8");
  headers.set("cache-control", "public, max-age=300");
  return new Response(html, { status: 200, headers });
}

async function ogImage(request, env, ctx, path) {
  const cache = typeof caches !== "undefined" ? caches.default : null;
  const key = new Request(new URL(request.url).toString(), { method: "GET" });
  const cached = cache && (await cache.match(key));
  if (cached) return cached;
  if (!env.API_URL) return new Response("Not configured", { status: 503 });
  let res;
  try {
    res = await fetch(`${env.API_URL.replace(/\/$/, "")}/api/og/${path.toLowerCase()}.png`, {
      signal: AbortSignal.timeout(20000),
    });
  } catch {
    return new Response("Image unavailable", { status: 504 });
  }
  if (!res.ok) return new Response("Image unavailable", { status: 502 });
  const out = new Response(res.body, {
    headers: { "content-type": "image/png", "cache-control": "public, max-age=3600" },
  });
  if (cache) ctx.waitUntil(cache.put(key, out.clone()));
  return out;
}

// Never forwarded from the browser: we set our own copies below.
const STRIP = ["host", "x-proxy-secret", "x-client-ip", "x-client-country", "x-forwarded-for", "x-real-ip"];

/**
 * Proxy /api/* to the backend. Adds the visitor's IP and country, signed with PROXY_SECRET so the backend
 * trusts them only from this worker (anyone can call the backend directly and send made-up headers).
 */
export async function apiProxy(request, env) {
  if (!env.API_URL) return Response.json({ error: "API not configured." }, { status: 503 });
  const url = new URL(request.url);
  const target = `${env.API_URL.replace(/\/$/, "")}${url.pathname}${url.search}`;
  const headers = new Headers(request.headers);
  for (const h of STRIP) headers.delete(h);
  const ip = request.headers.get("cf-connecting-ip");
  const country = request.cf?.country || request.headers.get("cf-ipcountry");
  if (env.PROXY_SECRET) {
    headers.set("x-proxy-secret", env.PROXY_SECRET);
    if (ip) headers.set("x-client-ip", ip);
    if (country) headers.set("x-client-country", country);
  }
  const init = { method: request.method, headers, redirect: "manual" };
  if (!["GET", "HEAD"].includes(request.method)) init.body = request.body;
  try {
    const res = await fetch(target, init);
    const out = new Response(res.body, res);
    out.headers.set("x-nivaya-proxy", "1");
    return out;
  } catch {
    return Response.json(
      { error: "Our server didn't answer. It may be waking up; please try again in a minute." },
      { status: 502 }
    );
  }
}

export default {
  async fetch(request, env, ctx) {
    const { pathname } = new URL(request.url);
    if (pathname.startsWith("/api/")) return apiProxy(request, env);
    const og = pathname.match(OG_RE);
    if (og) return ogImage(request, env, ctx, og[1]);
    const profile = pathname.match(PROFILE_RE);
    if (profile && request.method === "GET") return profilePage(request, env, profile[1]);
    return env.ASSETS.fetch(request);
  },
};
