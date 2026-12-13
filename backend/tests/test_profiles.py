import time
from datetime import date

import jwt
import pytest

import app as app_module
import config
import db
import profiles
import reports

URL = "https://proj.supabase.co"
SECRET = "test-secret-that-is-long-enough-for-hs256-0123456789"
VENUES = [{"id": "ieee-access", "name": "IEEE Access", "type": "journal", "publisher": "IEEE", "topics": []}]
COLLEGES = ["IIT Bombay", "NIT Warangal"]
THIS_YEAR = date.today().year
WORKS = {
    "10.1109/access.2024.1": {"title": ["Fast <i>retinal</i> screening"],
                              "author": [{"given": "Asha", "family": "Rao"}]},
    "10.1109/access.2024.2": {"title": ["Someone else's paper"], "author": [{"given": "Rohan", "family": "Mehta"}]},
}


def token(sub, name="Asha Rao"):
    claims = {"sub": sub, "aud": "authenticated", "iss": f"{URL}/auth/v1", "role": "authenticated",
              "email": f"{sub}@example.com", "exp": int(time.time()) + 3600, "user_metadata": {"full_name": name}}
    return {"Authorization": "Bearer " + jwt.encode(claims, SECRET, algorithm="HS256")}


@pytest.fixture
def store(tmp_path):
    return db.SqliteStore(str(tmp_path / "p.db"))


@pytest.fixture
def client(monkeypatch, store):
    monkeypatch.setattr(config, "SUPABASE_URL", URL)
    monkeypatch.setattr(config, "SUPABASE_JWT_SECRET", SECRET)
    monkeypatch.setattr(reports, "crossref_work", lambda doi, http=None: WORKS.get(doi))
    return app_module.create_app(venues=VENUES, watchlist={}, store=store, colleges=COLLEGES).test_client()


def paper(**kw):
    b = {"title": "Retinal screening on phones", "venue_id": "ieee-access", "year": THIS_YEAR,
         "outcome": "accepted", "link": ""}
    b.update(kw)
    return b


def setup_profile(client, sub="u1", **fields):
    body = {"username": "asha_rao", "college": "NIT Warangal", "branch": "CSE", "grad_year": THIS_YEAR,
            "linkedin_url": "linkedin.com/in/asha-rao", "github_url": "@asharao", **fields}
    r = client.patch("/api/me", json=body, headers=token(sub))
    assert r.status_code == 200, r.json
    return r.json["profile"]


# ---------------------------------------------------------------- validation

@pytest.mark.parametrize("name,ok", [
    ("asha_rao", True), ("a_1", True), ("ab", False), ("Asha", False), ("asha-rao", False), ("x" * 31, False),
    ("admin", False), ("settings", False), ("default", False), ("fuck_you", False),
])
def test_username_rules(name, ok):
    assert (profiles.username_error(name) is None) == ok


@pytest.mark.parametrize("raw,expected", [
    ("https://www.linkedin.com/in/asha-rao/", "https://www.linkedin.com/in/asha-rao"),
    ("in.linkedin.com/in/asha-rao?trk=x", "https://www.linkedin.com/in/asha-rao"),
    ("linkedin.com/in/asha-rao", "https://www.linkedin.com/in/asha-rao"),
])
def test_linkedin_normalised(raw, expected):
    row, errors = profiles.validate_profile_update({"linkedin_url": raw}, set())
    assert not errors and row["linkedin_url"] == expected


@pytest.mark.parametrize("raw", ["https://evil.example/in/asha", "linkedin.com/company/acme", "javascript:alert(1)"])
def test_linkedin_rejects_other_links(raw):
    _, errors = profiles.validate_profile_update({"linkedin_url": raw}, set())
    assert "linkedin_url" in errors


@pytest.mark.parametrize("raw", ["https://github.com/asharao", "github.com/asharao/", "@asharao", "asharao"])
def test_github_normalised(raw):
    row, errors = profiles.validate_profile_update({"github_url": raw}, set())
    assert not errors and row["github_url"] == "https://github.com/asharao"


def test_profile_update_validation_errors():
    _, errors = profiles.validate_profile_update(
        {"grad_year": 1999, "branch": "Underwater basket weaving", "is_private": "yes", "github_url": "bad url!"}, set())
    assert set(errors) == {"grad_year", "branch", "is_private", "github_url"}
    _, errors = profiles.validate_profile_update({}, set())
    assert errors
    row, errors = profiles.validate_profile_update({"branch": "other", "branch_other": "Agri Engg"}, set())
    assert not errors and row == {"branch": "Agri Engg"}


def test_paper_title_needed_without_doi():
    _, errors = profiles.validate_paper(paper(title=""), {"ieee-access"})
    assert "title" in errors
    row, errors = profiles.validate_paper(paper(title="", link="10.1109/access.2024.1"), {"ieee-access"})
    assert not errors and row["title"] is None


def test_verify_paper_levels_and_title_fill():
    row = {"title": None, "doi": "10.1109/access.2024.1"}
    reports_work = WORKS["10.1109/access.2024.1"]
    orig = reports.crossref_work
    try:
        reports.crossref_work = lambda doi, **k: reports_work if doi else None
        out = profiles.verify_paper(dict(row), "Asha Rao")
        assert out["verification"] == "verified_author" and out["verified"] is True
        assert out["title"] == "Fast retinal screening"  # Crossref markup stripped
        assert profiles.verify_paper(dict(row), "Rohan Mehta")["verification"] == "doi_found"
        reports.crossref_work = lambda doi, **k: None
        assert profiles.verify_paper({"title": "X", "doi": None}, "Asha Rao")["verification"] == "self_reported"
    finally:
        reports.crossref_work = orig


# ---------------------------------------------------------------- API

def test_me_patch_requires_login(client):
    assert client.patch("/api/me", json={"username": "asha_rao"}).status_code == 401


def test_profile_setup_and_public_view(client):
    p = setup_profile(client)
    assert p["username"] == "asha_rao" and p["github_url"] == "https://github.com/asharao"
    client.post("/api/me/papers", json=paper(), headers=token("u1"))
    r = client.get("/api/profiles/asha_rao")
    assert r.status_code == 200
    pub = r.json["profile"]
    assert pub["college"] == "NIT Warangal" and pub["counts"] == {"papers": 1, "accepted": 1, "verified": 0}
    assert "email" not in pub and "id" not in pub and "is_admin" not in pub and "is_owner" not in pub
    assert client.get("/api/profiles/ASHA_RAO").status_code == 200


def test_username_taken_and_availability(client):
    setup_profile(client)
    r = client.patch("/api/me", json={"username": "asha_rao"}, headers=token("u2", "Other Person"))
    assert r.status_code == 409 and "username" in r.json["fields"]
    assert client.get("/api/username-available?u=asha_rao", headers=token("u2")).json["available"] is False
    assert client.get("/api/username-available?u=asha_rao", headers=token("u1")).json["available"] is True  # own
    assert client.get("/api/username-available?u=new_name", headers=token("u2")).json["available"] is True
    assert client.get("/api/username-available?u=admin", headers=token("u2")).json["error"]


def test_papers_verification_title_fill_and_duplicates(client):
    setup_profile(client)
    h = token("u1")
    r = client.post("/api/me/papers", json=paper(title="", link="https://doi.org/10.1109/ACCESS.2024.1"), headers=h)
    assert r.status_code == 201
    assert r.json["paper"]["verification"] == "verified_author" and r.json["paper"]["title"] == "Fast retinal screening"
    r = client.post("/api/me/papers", json=paper(link="10.1109/access.2024.2"), headers=h)
    assert r.json["paper"]["verification"] == "doi_found"
    assert client.post("/api/me/papers", json=paper(link="10.1109/access.2024.1"), headers=h).status_code == 409
    r = client.post("/api/me/papers", json=paper(title="", link="10.1109/unknown.9"), headers=h)
    assert r.status_code == 400 and "title" in r.json["fields"]
    pub = client.get("/api/profiles/asha_rao").json["profile"]
    assert pub["counts"]["verified"] == 1 and pub["papers"][0]["venue_name"] == "IEEE Access"


def test_delete_only_own_paper(client):
    setup_profile(client)
    pid = client.post("/api/me/papers", json=paper(), headers=token("u1")).json["paper"]["id"]
    assert client.delete(f"/api/me/papers/{pid}", headers=token("u2", "Other")).status_code == 404
    assert client.delete(f"/api/me/papers/{pid}", headers=token("u1")).status_code == 200
    assert client.get("/api/me/papers", headers=token("u1")).json["papers"] == []


def test_paper_limit(client, monkeypatch):
    monkeypatch.setattr(profiles, "MAX_PAPERS", 2)
    setup_profile(client)
    for i in range(2):
        assert client.post("/api/me/papers", json=paper(title=f"Paper {i}"), headers=token("u1")).status_code == 201
    assert client.post("/api/me/papers", json=paper(title="One more"), headers=token("u1")).status_code == 400


def test_privacy_toggles(client):
    setup_profile(client)
    h = token("u1")
    client.post("/api/me/papers", json=paper(title="Accepted one"), headers=h)
    client.post("/api/me/papers", json=paper(title="Rejected one", outcome="rejected"), headers=h)

    client.patch("/api/me", json={"hide_college": True, "hide_rejected": True}, headers=h)
    pub = client.get("/api/profiles/asha_rao").json["profile"]
    assert pub["college"] is None
    assert [p["title"] for p in pub["papers"]] == ["Accepted one"] and pub["counts"]["papers"] == 1

    client.patch("/api/me", json={"is_private": True}, headers=h)
    missing = client.get("/api/profiles/nobody_here")
    private = client.get("/api/profiles/asha_rao")
    assert private.status_code == 404 and private.json == missing.json  # indistinguishable
    assert client.get("/api/profiles/asha_rao", headers=token("u2", "Other")).status_code == 404
    own = client.get("/api/profiles/asha_rao", headers=h)
    assert own.status_code == 200 and own.json["profile"]["is_owner"] and own.json["profile"]["is_private"]


def test_og_image(client):
    setup_profile(client)
    r = client.get("/api/og/u/asha_rao.png")
    assert r.status_code == 200 and r.mimetype == "image/png" and r.data[:8] == b"\x89PNG\r\n\x1a\n"
    assert "max-age" in r.headers["Cache-Control"]
    client.patch("/api/me", json={"is_private": True}, headers=token("u1"))
    private = client.get("/api/og/u/asha_rao.png").data
    assert private == client.get("/api/og/u/nobody_here.png").data  # generic card, no leak
    assert client.get("/api/og/default.png").data == private


def test_report_options_include_branches(client):
    assert "CSE" in client.get("/api/report-options").json["branches"]
