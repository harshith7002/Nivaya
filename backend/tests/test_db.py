import json

import pytest
import requests

import app as app_module
import db


class FakeResp:
    def __init__(self, status, body=None):
        self.status_code = status
        self._body = body
        self.text = json.dumps(body)

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def request(self, method, url, timeout, **kw):
        self.calls.append((method, url, kw))
        r = self.responses.pop(0)
        if isinstance(r, Exception):
            raise r
        return r


def store(responses, key="sb_secret_abc"):
    return db.SupabaseStore("https://p.supabase.co", key, session=FakeSession(responses))


def test_waitlist_insert_and_duplicate():
    s = store([FakeResp(201), FakeResp(409)])
    assert s.add_waitlist("a@b.co") is True
    assert s.add_waitlist("a@b.co") is False
    method, url, kw = s.http.calls[0]
    assert method == "POST" and url.endswith("/rest/v1/waitlist")
    assert kw["headers"]["apikey"] == "sb_secret_abc"
    assert "Authorization" not in kw["headers"]  # new-style secret keys are not JWTs


def test_legacy_jwt_key_also_sent_as_bearer():
    s = store([FakeResp(201)], key="eyJhbGciOi.legacy.key")
    s.add_waitlist("a@b.co")
    assert s.http.calls[0][2]["headers"]["Authorization"] == "Bearer eyJhbGciOi.legacy.key"


def test_waitlist_errors_raise_store_error():
    with pytest.raises(db.StoreError):
        store([FakeResp(500)]).add_waitlist("a@b.co")
    with pytest.raises(db.StoreError):
        store([requests.ConnectionError()]).add_waitlist("a@b.co")


def test_ensure_profile_upserts_then_reads():
    row = {"id": "u1", "email": "a@b.co", "full_name": "A"}
    s = store([FakeResp(201), FakeResp(200, [row])])
    assert s.ensure_profile({"sub": "u1", "email": "A@B.co", "user_metadata": {"name": "A"}}) == row
    (m1, u1, k1), (m2, u2, _) = s.http.calls
    assert m1 == "POST" and "on_conflict=id" in u1
    assert "ignore-duplicates" in k1["headers"]["Prefer"]
    assert k1["json"]["email"] == "a@b.co"
    assert m2 == "GET" and "id=eq.u1" in u2


def test_waitlist_endpoint_returns_503_when_store_down():
    s = store([FakeResp(503)])
    c = app_module.create_app(store=s).test_client()
    r = c.post("/api/waitlist", json={"email": "a@b.co"})
    assert r.status_code == 503 and "try again" in r.json["error"].lower()


def test_health_reports_storage(tmp_path):
    c = app_module.create_app(store=db.SqliteStore(str(tmp_path / "x.db"))).test_client()
    assert c.get("/api/health").json["storage"] == "sqlite"


def test_supabase_add_report_and_duplicate():
    saved = {"id": 7, "venue_id": "ieee-access", "year": 2026}
    s = store([FakeResp(201, [saved]), FakeResp(409, {"code": "23505"})])
    assert s.add_report({"venue_id": "ieee-access"}) == saved
    assert "return=representation" in s.http.calls[0][2]["headers"]["Prefer"]
    with pytest.raises(db.DuplicateError):
        s.add_report({"venue_id": "ieee-access"})


def test_supabase_reports_for_venues_filters_hidden():
    s = store([FakeResp(200, [{"venue_id": "a", "outcome": "accepted"}])])
    assert s.reports_for_venues(["a", "b-c"]) == [{"venue_id": "a", "outcome": "accepted"}]
    params = s.http.calls[0][2]["params"]
    assert params["hidden"] == "is.false" and params["venue_id"] == "in.(a,b-c)"
    assert "comment" not in params["select"] and "user_id" not in params["select"]  # stats never read private fields
    assert store([]).reports_for_venues([]) == []


def test_supabase_hide_and_admin_list():
    s = store([FakeResp(200, [{"id": 3, "hidden": True}]), FakeResp(200, []),
               FakeResp(200, [{"id": 3, "profiles": {"email": "a@b.co", "full_name": "A"}}])])
    assert s.set_report_hidden(3, True) == {"id": 3, "hidden": True}
    method, url, kw = s.http.calls[0]
    assert method == "PATCH" and url.endswith("outcome_reports?id=eq.3") and kw["json"] == {"hidden": True}
    assert s.set_report_hidden(4, True) is None
    rows = s.admin_list_reports(limit=5)
    assert rows == [{"id": 3, "reporter_email": "a@b.co", "reporter_name": "A"}]


def test_sqlite_upgrades_old_reports_table(tmp_path):
    import sqlite3
    path = str(tmp_path / "old.db")
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE outcome_reports (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL,"
                 " venue_id TEXT, venue_other TEXT, year INTEGER NOT NULL, outcome TEXT NOT NULL, review_weeks REAL,"
                 " fee_inr INTEGER, college TEXT, doi TEXT, link TEXT, verified INTEGER NOT NULL DEFAULT 0,"
                 " comment TEXT, hidden INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)")
    conn.execute("INSERT INTO outcome_reports (user_id, venue_id, year, outcome, verified, created_at)"
                 " VALUES ('u1', 'v', 2026, 'accepted', 1, 'x'), ('u2', 'v', 2026, 'accepted', 0, 'x')")
    conn.commit()
    conn.close()
    rows = db.SqliteStore(path).reports_for_venues(["v"])
    assert sorted((r["verification"], r["verified"]) for r in rows) == [("doi_found", False), ("self_reported", False)]


def test_supabase_profile_and_paper_methods():
    s = store([FakeResp(200, [{"id": "u1", "username": "asha"}]), FakeResp(200, []),
               FakeResp(409, {"code": "23505"}), FakeResp(200, [{"id": "u1", "username": "new"}]),
               FakeResp(201, [{"id": 5}]), FakeResp(409, {}), FakeResp(200, [{"id": 5}]), FakeResp(200, [])])
    assert s.get_profile_by_username("asha")["id"] == "u1"
    assert s.http.calls[0][2]["params"]["username"] == "eq.asha"
    assert s.get_profile_by_username("ghost") is None
    with pytest.raises(db.DuplicateError):
        s.update_profile("u1", {"username": "taken"})
    assert s.update_profile("u1", {"username": "new"})["username"] == "new"
    method, url, kw = s.http.calls[3]
    assert method == "PATCH" and kw["params"]["id"] == "eq.u1" and kw["json"] == {"username": "new"}
    assert s.add_paper({"title": "T"}) == {"id": 5}
    with pytest.raises(db.DuplicateError):
        s.add_paper({"title": "T"})
    assert s.delete_paper("u1", 5) is True
    assert s.http.calls[6][2]["params"] == {"id": "eq.5", "user_id": "eq.u1", "select": "id"}
    assert s.delete_paper("u2", 5) is False  # someone else's paper: nothing deleted


def test_supabase_feed_query():
    row = {"id": 1, "title": "T", "profiles": {"username": "a", "college": "X", "hide_college": False}}
    s = store([FakeResp(200, [row]), FakeResp(500, {})])
    rows = s.feed({"college": "NIT Warangal", "branch": "CSE", "venue_id": "ieee-access", "year": 2026,
                   "terms": ["deep", "cnn"], "verified_only": True}, limit=21, offset=20)
    assert rows[0]["student"]["username"] == "a" and "profiles" not in rows[0]
    p = s.http.calls[0][2]["params"]
    assert "profiles!inner(" in p["select"] and "email" not in p["select"]
    assert p["outcome"] == "eq.accepted" and p["profiles.is_private"] == "is.false"
    assert p["profiles.username"] == "not.is.null"
    assert p["profiles.college"] == "eq.NIT Warangal" and p["profiles.hide_college"] == "is.false"
    assert p["profiles.branch"] == "eq.CSE" and p["venue_id"] == "eq.ieee-access" and p["year"] == "eq.2026"
    assert p["verification"] == "eq.verified_author"
    assert p["and"] == "(title.ilike.*deep*,title.ilike.*cnn*)"
    assert (p["limit"], p["offset"]) == ("21", "20")
    assert p["order"] == "year.desc,created_at.desc,id.desc"
    with pytest.raises(db.StoreError):
        s.feed({}, limit=5)
