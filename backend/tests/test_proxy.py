"""The backend trusts the Cloudflare Worker's client IP/country headers only with the shared secret."""
import pytest

import app as app_module
import config
import db
import llm

CHROME = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
IDEA = "A lightweight CNN that detects plant leaf diseases from smartphone photos, deployed offline on phones."


@pytest.fixture
def store(tmp_path):
    return db.SqliteStore(str(tmp_path / "p.db"))


def make_client(monkeypatch, store, secret="s3cret", rate_limit=2):
    monkeypatch.setattr(config, "PROXY_SECRET", secret)
    monkeypatch.setattr(llm, "extract_keywords", lambda idea, field: {
        "domain": "computer vision", "subdomains": [], "keywords": ["deep learning"]})
    monkeypatch.setattr(llm, "generate_outline", lambda idea, field, ex: llm._fake_outline(idea))
    return app_module.create_app(store=store, rate_limit=rate_limit, usage_background=False).test_client()


def search(client, **headers):
    body = {"idea": IDEA, "field": "CS", "budget": "any", "timeline_months": 6}
    # The worker's own connection: Render's proxy appends the worker's address to X-Forwarded-For.
    return client.post("/api/analyze", json=body,
                       headers={"User-Agent": CHROME, "X-Forwarded-For": "104.28.0.1", **headers})


def countries(store):
    conn = store._connect()
    try:
        return [r[0] for r in conn.execute("SELECT country FROM usage_events ORDER BY id")]
    finally:
        conn.close()


def via_worker(ip, country="IN", secret="s3cret"):
    return {"X-Proxy-Secret": secret, "X-Client-IP": ip, "X-Client-Country": country}


def test_signed_worker_requests_carry_country(monkeypatch, store):
    c = make_client(monkeypatch, store)
    assert search(c, **via_worker("203.0.113.7", "np")).status_code == 200
    assert countries(store) == ["NP"]


def test_rate_limit_is_per_visitor_behind_the_worker(monkeypatch, store):
    c = make_client(monkeypatch, store, rate_limit=2)
    for _ in range(2):
        assert search(c, **via_worker("203.0.113.7")).status_code == 200
    assert search(c, **via_worker("203.0.113.7")).status_code == 429
    # Another visitor through the same worker IP is not blocked.
    assert search(c, **via_worker("198.51.100.9")).status_code == 200


@pytest.mark.parametrize("headers", [
    via_worker("203.0.113.7", secret="wrong"),
    {"X-Client-IP": "203.0.113.7", "X-Client-Country": "IN"},           # no secret at all
    via_worker("203.0.113.7", secret=""),
])
def test_unsigned_headers_are_ignored(monkeypatch, store, headers):
    c = make_client(monkeypatch, store, rate_limit=1)
    assert search(c, **headers).status_code == 200
    # Spoofing a new IP doesn't get around the limit: the request is keyed on the real connection.
    other = {**headers, "X-Client-IP": "198.51.100.9"}
    assert search(c, **other).status_code == 429
    assert countries(store) == [None]


def test_backend_without_secret_trusts_nothing(monkeypatch, store):
    c = make_client(monkeypatch, store, secret="", rate_limit=1)
    assert search(c, **via_worker("203.0.113.7", secret="")).status_code == 200
    assert search(c, **via_worker("198.51.100.9", secret="")).status_code == 429


def test_bad_ip_or_country_from_worker(monkeypatch, store):
    c = make_client(monkeypatch, store, rate_limit=5)
    assert search(c, **via_worker("not-an-ip", "XX")).status_code == 200
    assert countries(store) == [None]  # XX = unknown; the IP falls back to the connection


def test_direct_cloudflare_header_still_works_without_the_worker(monkeypatch, store):
    c = make_client(monkeypatch, store)
    assert search(c, **{"CF-IPCountry": "BD"}).status_code == 200
    assert countries(store) == ["BD"]


def test_worker_country_wins_over_a_cf_header(monkeypatch, store):
    c = make_client(monkeypatch, store)
    assert search(c, **via_worker("203.0.113.7", "ID"), **{"CF-IPCountry": "US"}).status_code == 200
    assert countries(store) == ["ID"]
