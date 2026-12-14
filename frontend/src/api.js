// Same origin by default: in production the Cloudflare Worker proxies /api/* to the backend (adding the
// visitor's country), and in dev Vite proxies it. VITE_API_URL is only an override to call a backend directly.
const BASE = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");

async function post(path, body, timeoutMs = 90000, token = null) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let res;
  try {
    res = await fetch(`${BASE}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: JSON.stringify(body),
      signal: controller.signal,
    });
  } catch (err) {
    if (err?.name === "AbortError") {
      throw new Error("The server took too long to respond. Please try again.");
    }
    throw new Error(failureMessage("network"));
  } finally {
    clearTimeout(timer);
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(data.error || (RETRY_STATUS.has(res.status) ? failureMessage("network") : `Request failed (${res.status})`));
    err.fields = data.fields;
    throw err;
  }
  return data;
}

// The backend runs on Render's free plan, which sleeps after ~15 idle minutes and takes up to a minute to
// wake. While it wakes, requests time out or come back as 502/503 (often without CORS headers, so the
// browser reports a network error). GET requests are safe to repeat, so they retry until the server is up.
const WAKE_BUDGET_MS = 75000;
const RETRY_STATUS = new Set([502, 503, 504]);
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function failureMessage(kind) {
  if (typeof navigator !== "undefined" && navigator.onLine === false) {
    return "You seem to be offline. Check your connection and try again.";
  }
  return kind === "timeout"
    ? "The server took too long to respond. Please try again."
    : "Our server didn't answer. It sleeps when nobody's using it and can take a minute to wake up. Please try again shortly.";
}

async function attempt(method, path, { body, token, timeoutMs }) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (token) headers.Authorization = `Bearer ${token}`;
  try {
    const res = await fetch(`${BASE}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    });
    return { res };
  } catch (err) {
    return { failure: err?.name === "AbortError" ? "timeout" : "network" };
  } finally {
    clearTimeout(timer);
  }
}

// JSON request with optional bearer token. Errors carry .status and .fields (per-field messages).
// GETs retry with growing pauses while the server wakes; other methods are tried once.
async function request(method, path, { body, token, timeoutMs = 25000, budgetMs = WAKE_BUDGET_MS } = {}) {
  const retry = method === "GET";
  const started = Date.now();
  let pause = 1500;
  for (;;) {
    const { res, failure } = await attempt(method, path, { body, token, timeoutMs });
    const wakingUp = failure || RETRY_STATUS.has(res.status);
    const offline = typeof navigator !== "undefined" && navigator.onLine === false;
    if (wakingUp && retry && !offline && Date.now() - started + pause < budgetMs) {
      await sleep(pause);
      pause = Math.min(pause * 2, 10000);
      continue;
    }
    if (failure) throw new Error(failureMessage(retry ? "network" : failure));
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const e = new Error(
        data.error || (RETRY_STATUS.has(res.status) ? failureMessage("network") : `Request failed (${res.status})`)
      );
      e.status = res.status;
      e.fields = data.fields;
      throw e;
    }
    return data;
  }
}

const get = (path, token) => request("GET", path, { token });

let optionsPromise = null;
export function getReportOptions() {
  optionsPromise ??= request("GET", "/api/report-options").catch((e) => {
    optionsPromise = null;
    throw e;
  });
  return optionsPromise;
}
export const submitReport = (token, body) => request("POST", "/api/reports", { token, body });
export const getVenueStats = (ids) =>
  ids.length ? request("GET", `/api/venues/stats?ids=${ids.map(encodeURIComponent).join(",")}`) : Promise.resolve({ stats: {} });
export const adminListReports = (token) => request("GET", "/api/admin/reports?limit=200", { token });
export const adminSetHidden = (token, id, hidden) =>
  request("PATCH", `/api/admin/reports/${id}`, { token, body: { hidden } });

export const getMe = (token) => get("/api/me", token);

// ---------------------------------------------------------------- profiles (Phase 2)
export const updateMe = (token, body) => request("PATCH", "/api/me", { token, body });
export const checkUsername = (token, u) =>
  request("GET", `/api/username-available?u=${encodeURIComponent(u)}`, { token });
export const getProfile = (username, token) =>
  request("GET", `/api/profiles/${encodeURIComponent(username)}`, { token });
export const getMyPapers = (token) => request("GET", "/api/me/papers", { token });
export const addPaper = (token, body) => request("POST", "/api/me/papers", { token, body });
export const deletePaper = (token, id) => request("DELETE", `/api/me/papers/${id}`, { token });
// The token (if signed in) only marks the search as signed-in in our anonymous usage stats.
export const analyze = (payload, token) => post("/api/analyze", payload, 90000, token);
export const adminStats = (token, days = 30) => request("GET", `/api/admin/stats?days=${days}`, { token });
export const joinWaitlist = (email) => post("/api/waitlist", { email });

// ---------------------------------------------------------------- explore (Phase 3)
export const getExplore = (params) => {
  const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== "" && v != null)).toString();
  return request("GET", `/api/explore${qs ? `?${qs}` : ""}`);
};
export const getLeaderboard = (year, country) => {
  const qs = new URLSearchParams(Object.entries({ year, country }).filter(([, v]) => v)).toString();
  return request("GET", `/api/leaderboard${qs ? `?${qs}` : ""}`);
};
export const getFx = () => request("GET", "/api/fx");
// Interactive search: one quick try, no wake-up retries (the next keystroke searches again).
export const searchInstitutions = (q) =>
  request("GET", `/api/institutions?q=${encodeURIComponent(q)}`, { timeoutMs: 12000, budgetMs: 0 });
export const getVenue = (id) => request("GET", `/api/venues/${encodeURIComponent(id)}`);
export const getHealth = () => request("GET", "/api/health", { timeoutMs: 15000 });
