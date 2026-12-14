"""First-party usage stats: event logging on /api/analyze and the admin stats endpoint."""
import json
import time
from datetime import datetime, timedelta, timezone

import jwt
import pytest

import app as app_module
import config
import db
import llm
import usage

URL = "https://proj.supabase.co"
SECRET = "test-secret-that-is-long-enough-for-hs256-0123456789"
CHROME = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
SAFARI_IOS = ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) "
              "Version/18.1 Mobile/15E148 Safari/604.1")
IDEA = "A lightweight CNN that detects plant leaf diseases from smartphone photos, deployed offline on phones."


def token(sub, name="Asha Rao"):
    claims = {"sub": sub, "aud": "authenticated", "iss": f"{URL}/auth/v1", "role": "authenticated",
              "email": f"{sub}@example.com", "exp": int(time.time()) + 3600, "user_metadata": {"full_name": name}}
    return "Bearer " + jwt.encode(claims, SECRET, algorithm="HS256")


# ---------------------------------------------------------------- user agents and events

@pytest.mark.parametrize("ua", [
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) HeadlessChrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/79.0.3945.88 Safari/537.36",
    "python-requests/2.32.3",
    "curl/8.7.1",
    "Wget/1.21",
    "Go-http-client/2.0",
    "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
    "Mozilla/5.0 (compatible; bingbot/2.0)",
    "facebookexternalhit/1.1",
    "",
    None,
])
def test_bots_and_headless_are_skipped(ua):
    assert usage.is_bot(ua)
    assert usage.build_event({"User-Agent": ua} if ua is not None else {}, signed_in=False) is None


@pytest.mark.parametrize("ua,family", [
    (CHROME, "Chrome"),
    (SAFARI_IOS, "Safari"),
    ("Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) Gecko/20100101 Firefox/133.0", "Firefox"),
    (CHROME + " Edg/131.0.0.0", "Edge"),
    (CHROME + " OPR/115.0.0.0", "Opera"),
    ("Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) SamsungBrowser/26.0 "
     "Chrome/122.0.0.0 Mobile Safari/537.36", "Samsung Internet"),
    ("Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 CriOS/131.0 Mobile/15E148 "
     "Safari/604.1", "Chrome"),
    ("SomeNewBrowser/1.0", "Other"),
])
def test_real_browsers_are_kept_with_family(ua, family):
    assert not usage.is_bot(ua)
    assert usage.ua_family(ua) == family


def test_event_shape_and_country():
    e = usage.build_event({"User-Agent": CHROME, "CF-IPCountry": "in"}, signed_in=True, ok=False)
    assert e == {"event": "analyze", "country": "IN", "signed_in": True, "ua_family": "Chrome", "ok": False}
    for raw in ("XX", "T1", "", None, "India"):
        headers = {"User-Agent": CHROME, **({"CF-IPCountry": raw} if raw is not None else {})}
        assert usage.build_event(headers, signed_in=False)["country"] is None
    assert set(e) == {"event", "country", "signed_in", "ua_family", "ok"}  # no IP, no full UA, no user id


def test_record_never_raises():
    class Broken:
        def add_usage_event(self, row):
            raise db.StoreError("table missing")
    usage.record(Broken(), {"event": "analyze"}, background=False)  # logged, not raised
    usage.record(Broken(), None, background=False)


# ---------------------------------------------------------------- /api/analyze logging

@pytest.fixture
def store(tmp_path):
    return db.SqliteStore(str(tmp_path / "u.db"))


@pytest.fixture
def client(monkeypatch, store):
    monkeypatch.setattr(config, "SUPABASE_URL", URL)
    monkeypatch.setattr(config, "SUPABASE_JWT_SECRET", SECRET)
    monkeypatch.setattr(llm, "extract_keywords", lambda idea, field: {
        "domain": "computer vision", "subdomains": [], "keywords": ["deep learning", "image processing"]})
    monkeypatch.setattr(llm, "generate_outline", lambda idea, field, ex: llm._fake_outline(idea))
    return app_module.create_app(store=store, rate_limit=50, usage_background=False).test_client()


def events(store):
    conn = store._connect()
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM usage_events ORDER BY id")]
    finally:
        conn.close()


def search(client, ua=CHROME, auth=None, country="IN", **body):
    headers = {"User-Agent": ua}
    if country:
        headers["CF-IPCountry"] = country
    if auth:
        headers["Authorization"] = auth
    b = {"idea": IDEA, "field": "CS", "budget": "any", "timeline_months": 6, **body}
    return client.post("/api/analyze", json=b, headers=headers)


def test_search_is_logged_anonymously(client, store):
    assert search(client).status_code == 200
    assert search(client, ua=SAFARI_IOS, country="ID", auth=token("u1")).status_code == 200
    rows = events(store)
    assert [(r["country"], r["signed_in"], r["ua_family"], r["ok"]) for r in rows] == [
        ("IN", 0, "Chrome", 1), ("ID", 1, "Safari", 1)]
    assert "ip" not in rows[0] and "user_id" not in rows[0]


def test_invalid_or_bad_token_still_counts_as_signed_out(client, store):
    assert search(client, auth="Bearer not-a-jwt").status_code == 200
    assert events(store)[0]["signed_in"] == 0


def test_bots_admins_and_invalid_requests_are_not_logged(client, store):
    search(client, ua="python-requests/2.32")
    search(client, ua="Mozilla/5.0 HeadlessChrome/120.0 Safari/537.36")
    search(client, ua="Mozilla/5.0 Chrome/79.0.3945.0 Safari/537.36")
    search(client, ua="curl/8.7.1")
    store.ensure_profile({"sub": "boss", "email": "boss@example.com"})
    store.set_admin("boss")
    assert search(client, auth=token("boss", "Boss")).status_code == 200
    assert search(client, field="Astrology").status_code == 400  # validation errors aren't searches
    assert events(store) == []


def test_failed_search_is_logged_as_not_ok(client, store, monkeypatch):
    def busy(idea, field):
        raise llm.LLMError("rate limited")
    monkeypatch.setattr(llm, "extract_keywords", busy)
    assert search(client).status_code == 503
    assert [r["ok"] for r in events(store)] == [0]


def test_logging_failure_does_not_break_search(client, store, monkeypatch):
    monkeypatch.setattr(store, "add_usage_event", lambda row: (_ for _ in ()).throw(db.StoreError("no table")))
    assert search(client).status_code == 200


# ---------------------------------------------------------------- /api/admin/stats

def test_admin_stats_requires_admin(client, store):
    assert client.get("/api/admin/stats").status_code == 401
    assert client.get("/api/admin/stats", headers={"Authorization": token("u1")}).status_code == 403


def test_admin_stats_counts_per_day(client, store):
    now = datetime.now(timezone.utc)
    yesterday = (now - timedelta(days=1)).isoformat()
    long_ago = (now - timedelta(days=40)).isoformat()
    for country, when in (("IN", None), ("IN", None), ("ID", yesterday), (None, yesterday), ("NG", long_ago)):
        store.add_usage_event({"event": "analyze", "country": country, "signed_in": False, "ua_family": "Chrome"},
                              created_at=when)
    store.ensure_profile({"sub": "boss", "email": "boss@example.com"})
    store.set_admin("boss")
    store.ensure_profile({"sub": "u1", "email": "u1@example.com"})  # a real signup today

    r = client.get("/api/admin/stats?days=7", headers={"Authorization": token("boss", "Boss")})
    assert r.status_code == 200, r.json
    d = r.json
    assert d["days"] == 7 and len(d["searches"]) == 7 and d["to"] == now.date().isoformat()
    assert d["searches"][-1] == {"day": now.date().isoformat(), "n": 2}
    assert d["searches"][-2]["n"] == 2
    assert d["totals"] == {"searches": 4, "signups": 1, "reports": 0}  # 40-day-old search and the admin excluded
    assert d["countries"][0] == {"country": "IN", "n": 2}
    assert {"country": None, "n": 1} in d["countries"] and all(c["country"] != "NG" for c in d["countries"])

    assert len(client.get("/api/admin/stats?days=abc", headers={"Authorization": token("boss")}).json["searches"]) == 30
    assert client.get("/api/admin/stats?days=9999", headers={"Authorization": token("boss")}).json["days"] == 365


def test_admin_stats_when_store_fails(client, store, monkeypatch):
    store.ensure_profile({"sub": "boss", "email": "boss@example.com"})
    store.set_admin("boss")
    monkeypatch.setattr(store, "usage_stats", lambda since: (_ for _ in ()).throw(db.StoreError("no function")))
    r = client.get("/api/admin/stats", headers={"Authorization": token("boss")})
    assert r.status_code == 503 and "0005" in r.json["error"]


# ---------------------------------------------------------------- Supabase calls

class Resp:
    def __init__(self, status, body=None):
        self.status_code = status
        self._body = body
        self.text = json.dumps(body)

    def json(self):
        return self._body


class Session:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def request(self, method, url, timeout, **kw):
        self.calls.append((method, url, kw))
        return self.responses.pop(0)


def test_supabase_usage_calls():
    s = Session(Resp(201), Resp(200, {"searches": [], "signups": [], "reports": [], "countries": []}), Resp(404))
    store = db.SupabaseStore(URL, "sb_secret_x", session=s)
    store.add_usage_event({"event": "analyze", "country": "IN"})
    assert s.calls[0][0] == "POST" and s.calls[0][1].endswith("/rest/v1/usage_events")
    since = datetime(2026, 12, 1, tzinfo=timezone.utc)
    assert store.usage_stats(since)["countries"] == []
    assert s.calls[1][1].endswith("/rest/v1/rpc/admin_usage_stats")
    assert s.calls[1][2]["json"] == {"since": "2026-12-01T00:00:00+00:00"}
    with pytest.raises(db.StoreError):
        store.usage_stats(since)
