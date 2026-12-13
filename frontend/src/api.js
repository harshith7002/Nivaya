const BASE = (import.meta.env.VITE_API_URL || "").replace(/\/$/, "");

async function post(path, body, timeoutMs = 90000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let res;
  try {
    res = await fetch(`${BASE}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal: controller.signal,
    });
  } catch (err) {
    if (err?.name === "AbortError") {
      throw new Error("The server took too long to respond. Please try again.");
    }
    throw new Error("Couldn't reach the server. Check your connection and try again.");
  } finally {
    clearTimeout(timer);
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const err = new Error(data.error || `Request failed (${res.status})`);
    err.fields = data.fields;
    throw err;
  }
  return data;
}

async function get(path, token, timeoutMs = 30000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let res;
  try {
    res = await fetch(`${BASE}${path}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      signal: controller.signal,
    });
  } catch {
    throw new Error("Couldn't reach the server. Check your connection and try again.");
  } finally {
    clearTimeout(timer);
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}

// JSON request with optional bearer token. Errors carry .status and .fields (per-field messages).
async function request(method, path, { body, token, timeoutMs = 30000 } = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (token) headers.Authorization = `Bearer ${token}`;
  let res;
  try {
    res = await fetch(`${BASE}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    });
  } catch (err) {
    throw new Error(
      err?.name === "AbortError"
        ? "The server took too long to respond. Please try again."
        : "Couldn't reach the server. Check your connection and try again."
    );
  } finally {
    clearTimeout(timer);
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const e = new Error(data.error || `Request failed (${res.status})`);
    e.status = res.status;
    e.fields = data.fields;
    throw e;
  }
  return data;
}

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
export const analyze = (payload) => post("/api/analyze", payload);
export const joinWaitlist = (email) => post("/api/waitlist", { email });

// ---------------------------------------------------------------- explore (Phase 3)
export const getExplore = (params) => {
  const qs = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== "" && v != null)).toString();
  return request("GET", `/api/explore${qs ? `?${qs}` : ""}`);
};
export const getLeaderboard = (year) => request("GET", `/api/leaderboard${year ? `?year=${year}` : ""}`);
export const getVenue = (id) => request("GET", `/api/venues/${encodeURIComponent(id)}`);
export const getHealth = () => request("GET", "/api/health", { timeoutMs: 15000 });
