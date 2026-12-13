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
