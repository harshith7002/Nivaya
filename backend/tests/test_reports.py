import time
from datetime import date

import jwt
import pytest

import app as app_module
import config
import db
import names
import reports
from profanity import contains_profanity

URL = "https://proj.supabase.co"
SECRET = "test-secret-that-is-long-enough-for-hs256-0123456789"
VENUES = [
    {"id": "ieee-access", "name": "IEEE Access", "type": "journal", "publisher": "IEEE", "topics": []},
    {"id": "icvgip", "name": "ICVGIP", "type": "conference", "publisher": "ACM", "topics": []},
]
COLLEGES = ["IIT Bombay", "NIT Warangal"]
TODAY = date.today()


def token(sub, email=None, name=None):
    claims = {"sub": sub, "aud": "authenticated", "iss": f"{URL}/auth/v1", "role": "authenticated",
              "email": email or f"{sub}@example.com", "exp": int(time.time()) + 3600,
              "user_metadata": {"full_name": name} if name else {}}
    return {"Authorization": "Bearer " + jwt.encode(claims, SECRET, algorithm="HS256")}


@pytest.fixture
def store(tmp_path):
    return db.SqliteStore(str(tmp_path / "r.db"))


@pytest.fixture
def client(monkeypatch, store):
    monkeypatch.setattr(config, "SUPABASE_URL", URL)
    monkeypatch.setattr(config, "SUPABASE_JWT_SECRET", SECRET)
    works = {"10.1109/access.2024.1": {"author": [{"given": "Asha", "family": "Rao"},
                                                  {"given": "V. K.", "family": "Iyer"}]}}
    monkeypatch.setattr(reports, "crossref_work", lambda doi, http=None: works.get(doi))
    return app_module.create_app(venues=VENUES, watchlist={}, store=store, colleges=COLLEGES).test_client()


def report(**kw):
    b = {"venue_id": "ieee-access", "year": TODAY.year, "outcome": "accepted", "review_weeks": 8,
         "fee_inr": 0, "college": "IIT Bombay", "link": "", "comment": "Smooth review."}
    b.update(kw)
    return b


# ---------------------------------------------------------------- profanity

@pytest.mark.parametrize("text", ["what the fuck", "F0CK this", "fuuuuck", "total chutiya reviewers", "bhenchod", "BSDK"])
def test_profanity_caught(text):
    assert contains_profanity(text)


@pytest.mark.parametrize("text", ["Gandhi Nagar campus", "flame retardant coatings", "laudable reviewers",
                                  "used randint for seeds", "Monte Carlo (MC) sims", "assessment was fair",
                                  "Scunthorpe", "Dickens", ""])
def test_profanity_not_overblocking(text):
    assert not contains_profanity(text)


# ---------------------------------------------------------------- links

@pytest.mark.parametrize("raw,doi,kind", [
    ("10.1109/ACCESS.2024.1234567", "10.1109/access.2024.1234567", "doi"),
    ("doi: 10.1007/s12046-023-02201-x", "10.1007/s12046-023-02201-x", "doi"),
    ("https://doi.org/10.1145/3570991.3571000", "10.1145/3570991.3571000", "doi"),
    ("https://link.springer.com/article/10.1007/s00521-024-09999-1", "10.1007/s00521-024-09999-1", "doi"),
    ("https://ieeexplore.ieee.org/document/10123456", None, "ieee"),
    ("https://ieeexplore.ieee.org/abstract/document/10123456/", None, "ieee"),
    ("https://arxiv.org/abs/2401.01234v2", None, "arxiv"),
    ("https://arxiv.org/pdf/2401.01234.pdf", None, "arxiv"),
    ("", None, None),
])
def test_parse_link(raw, doi, kind):
    out = reports.parse_link(raw)
    assert out["doi"] == doi and out["kind"] == kind


@pytest.mark.parametrize("raw", ["https://predatory-journal.example/paper/1", "not a link", "javascript:alert(1)",
                                 "https://evil.example/10.1109/x"])
def test_parse_link_rejects_other_sites(raw):
    with pytest.raises(reports.LinkError):
        reports.parse_link(raw)


class FakeResp:
    def __init__(self, code, body=None):
        self.status_code, self.body = code, body

    def json(self):
        if self.body is None:
            raise ValueError("no json")
        return self.body


class FakeHttp:
    def __init__(self, resp):
        self.resp, self.urls = resp, []

    def get(self, url, headers, timeout):
        self.urls.append(url)
        assert "mailto:" in headers["User-Agent"]
        return self.resp


WORK = {"message": {"author": [{"given": "K.", "family": "Harshith"}, {"given": "Priya", "family": "Sharma"},
                               {"name": "IEEE Robotics Society"}]}}


def test_check_doi_three_levels():
    http = FakeHttp(FakeResp(200, WORK))
    assert reports.check_doi("10.1109/access.2024.1", "Harshith Kumar", http=http) == reports.VERIFIED_AUTHOR
    assert http.urls == ["https://api.crossref.org/works/10.1109/access.2024.1"]
    assert reports.check_doi("10.1109/x", "Rahul Verma", http=FakeHttp(FakeResp(200, WORK))) == reports.DOI_FOUND
    assert reports.check_doi("10.1109/x", None, http=FakeHttp(FakeResp(200, WORK))) == reports.DOI_FOUND
    assert reports.check_doi("10.1109/nope", "Harshith Kumar", http=FakeHttp(FakeResp(404))) == reports.SELF_REPORTED
    assert reports.check_doi("10.1109/x", "Harshith Kumar", http=FakeHttp(FakeResp(200))) == reports.SELF_REPORTED
    assert reports.check_doi(None, "Harshith Kumar") == reports.SELF_REPORTED

    class Down:
        def get(self, *a, **k):
            raise reports.requests.ConnectionError()

    assert reports.check_doi("10.1/x", "Harshith Kumar", http=Down()) == reports.SELF_REPORTED


@pytest.mark.parametrize("user,given,family", [
    ("Asha Rao", "Asha", "Rao"),                       # exact
    ("Asha Rao", "A.", "Rao"),                         # initial
    ("Asha Rao", "Rao", "Asha"),                       # swapped given/family
    ("Asha Rao", "Asha K.", "Rao"),                    # extra middle initial
    ("Harshith Kumar", "K.", "Harshith"),              # surname initial first (south Indian style)
    ("Anil Kumar Sharma", "A.K.", "Sharma"),           # joined initials
    ("Anil Kumar Sharma", "Anil", "Sharma"),           # middle name dropped
    ("Harshith Reddy", "Harshit", "Reddy"),            # spelling variant
    ("José Núñez", "Jose", "Nunez"),                   # accents
    ("SHRUTI IYER", "shruti", "iyer"),                 # case
    ("Venkatesh", "", "Venkatesh"),                    # single-name user and author
    ("Kavya M", "Kavya", "M"),                         # Google name with surname initial
    ("Kavya M", "Kavya", "Menon"),                     # user initial, author full surname
    ("G. E. Hinton", "Geoffrey E.", "Hinton"),         # user's name written with initials
])
def test_name_matches(user, given, family):
    assert names.is_author(user, [{"given": given, "family": family}])


@pytest.mark.parametrize("user,given,family", [
    ("Asha Rao", "Rahul", "Rao"),                      # same surname, different person
    ("Asha Rao", "", "Rao"),                           # lone shared surname
    ("Asha Rao", "B.", "Rao"),                         # wrong initial
    ("Asha Rao", "Asha", "Reddy"),                     # same given name only
    ("Harsha Rao", "Harshith", "Rao"),                 # similar but different given name
    ("Venkatesh", "Venkatesh", "Prasad"),              # author has a surname the user doesn't
    ("Kavya M", "Kavya", "Nair"),                      # initial doesn't fit the surname
    ("G. Hinton", "Geoffrey", "Everest"),              # initials alone can't carry a match
    ("Kavya M", "Kavya", ""),                          # user gave 2 tokens, author only shares one
    ("", "Asha", "Rao"),
    (None, "Asha", "Rao"),
])
def test_name_does_not_match(user, given, family):
    assert not names.is_author(user, [{"given": given, "family": family}])


def test_name_match_ignores_organisation_authors_and_bad_data():
    assert not names.is_author("Asha Rao", [{"name": "Asha Rao Foundation"}, "Asha Rao", None])
    assert not names.is_author("Asha Rao", None)


# ---------------------------------------------------------------- validation

def validate(**kw):
    return reports.validate_report(report(**kw), {v["id"] for v in VENUES}, set(COLLEGES))


def test_valid_report():
    row, errors = validate(link="10.1109/ACCESS.2024.1")
    assert not errors
    assert row["doi"] == "10.1109/access.2024.1" and row["link"] == "https://doi.org/10.1109/access.2024.1"


@pytest.mark.parametrize("bad,field", [
    ({"venue_id": "made-up"}, "venue"),
    ({"venue_id": "other", "venue_other": "ab"}, "venue"),
    ({"year": TODAY.year + 1}, "year"),
    ({"year": 1999}, "year"),
    ({"outcome": "pending"}, "outcome"),
    ({"review_weeks": -1}, "review_weeks"),
    ({"review_weeks": "abc"}, "review_weeks"),
    ({"fee_inr": 600000}, "fee_inr"),
    ({"college": "Fake Institute"}, "college"),
    ({"college": "other", "college_other": "x"}, "college"),
    ({"link": "https://random.example"}, "link"),
    ({"comment": "x" * 301}, "comment"),
    ({"comment": "great venue, see www.spam.example"}, "comment"),
    ({"comment": "reviewers were chutiya"}, "comment"),
])
def test_invalid_reports(bad, field):
    row, errors = validate(**bad)
    assert row is None and field in errors


def test_other_venue_and_college_allowed():
    row, errors = validate(venue_id="other", venue_other="Some Regional Conference", college="other",
                           college_other="Govt. Engineering College, Thrissur", review_weeks="", fee_inr=None)
    assert not errors
    assert row["venue_id"] is None and row["college"].startswith("Govt.")
    assert row["review_weeks"] is None and row["fee_inr"] is None


# ---------------------------------------------------------------- stats

def rows(*specs):
    level = {True: reports.VERIFIED_AUTHOR, False: reports.SELF_REPORTED, "doi": reports.DOI_FOUND}
    return [{"venue_id": "v", "outcome": o, "review_weeks": w, "fee_inr": f, "college": c,
             "verification": level[vf], "verified": vf is True} for o, w, f, c, vf in specs]


def test_stats_hidden_below_threshold():
    s = reports.venue_stats(rows(("accepted", 4, 0, "IIT Bombay", True), ("rejected", 6, None, None, False)))
    assert s == {"n": 2, "enough": False, "needed": 1}


def test_stats_aggregates():
    s = reports.venue_stats(rows(
        ("accepted", 4, 8000, "IIT Bombay", True),
        ("accepted", 10, 12000, "iit bombay", False),
        ("rejected", 6, None, "NIT Warangal", "doi"),
        ("withdrawn", None, None, None, False),
    ))
    assert s["enough"] and s["n"] == 4
    assert s["acceptance_rate"] == round(2 / 3, 2)  # withdrawn doesn't count
    assert s["median_review_weeks"] == 6 and s["median_fee_inr"] == 10000
    assert s["verified"] == 1  # only "Verified author"; "DOI found" doesn't count
    assert s["top_college"] == {"name": "IIT Bombay", "count": 2}


def test_single_college_not_singled_out():
    s = reports.venue_stats(rows(*[("accepted", 4, 0, c, False) for c in ("A", "B", "C")]))
    assert s["top_college"] is None


# ---------------------------------------------------------------- API

def test_report_requires_login(client):
    assert client.post("/api/reports", json=report()).status_code == 401


def test_report_options(client):
    d = client.get("/api/report-options").json
    assert [v["id"] for v in d["venues"]] == ["icvgip", "ieee-access"]  # sorted by name
    assert d["colleges"] == COLLEGES and d["max_year"] == TODAY.year


def test_submit_verification_levels(client, store):
    doi = report(link="10.1109/access.2024.1")
    r = client.post("/api/reports", json=doi, headers=token("u1", name="Asha Rao"))
    assert r.status_code == 201 and r.json["report"]["verification"] == "verified_author"
    assert r.json["report"]["verified"] is True
    r = client.post("/api/reports", json=doi, headers=token("u2", name="Vikram Iyer"))  # V. K. Iyer
    assert r.json["report"]["verification"] == "verified_author"
    r = client.post("/api/reports", json=doi, headers=token("u3", name="Rohan Mehta"))
    assert r.json["report"]["verification"] == "doi_found" and r.json["report"]["verified"] is False
    r = client.post("/api/reports", json=report(link="https://arxiv.org/abs/2401.01234"), headers=token("u4", name="Asha Rao"))
    assert r.json["report"]["verification"] == "self_reported"

    s = client.get("/api/venues/stats?ids=ieee-access").json["stats"]["ieee-access"]
    assert s["n"] == 4 and s["verified"] == 2


def test_author_match_uses_stored_profile_name_not_token(client):
    # First sign-in stores the Google name. A later token with edited user_metadata must not change the match.
    client.get("/api/me", headers=token("u1", name="Rohan Mehta"))
    r = client.post("/api/reports", json=report(link="10.1109/access.2024.1"), headers=token("u1", name="Asha Rao"))
    assert r.json["report"]["verification"] == "doi_found"


def test_one_report_per_venue_per_year(client):
    h = token("u1")
    assert client.post("/api/reports", json=report(), headers=h).status_code == 201
    dup = client.post("/api/reports", json=report(outcome="rejected"), headers=h)
    assert dup.status_code == 409 and str(TODAY.year) in dup.json["error"]
    assert client.post("/api/reports", json=report(year=TODAY.year - 1), headers=h).status_code == 201
    other = report(venue_id="other", venue_other="Tiny Conf")
    assert client.post("/api/reports", json=other, headers=h).status_code == 201
    assert client.post("/api/reports", json={**other, "venue_other": "TINY CONF"}, headers=h).status_code == 409


def test_validation_errors_do_not_use_rate_limit(client):
    h = token("u1")
    for _ in range(8):
        assert client.post("/api/reports", json=report(outcome="nope"), headers=h).status_code == 400
    assert client.post("/api/reports", json=report(), headers=h).status_code == 201


def test_report_rate_limit_per_user(client):
    h = token("u1")
    for y in range(5):
        assert client.post("/api/reports", json=report(year=TODAY.year - y), headers=h).status_code == 201
    assert client.post("/api/reports", json=report(year=TODAY.year - 6), headers=h).status_code == 429


def test_stats_endpoint_threshold_cache_and_hide(client, store):
    assert client.get("/api/venues/stats?ids=ieee-access").json["stats"]["ieee-access"]["enough"] is False
    for i, outcome in enumerate(["accepted", "accepted", "rejected"]):
        client.post("/api/reports", json=report(outcome=outcome), headers=token(f"s{i}"))
    s = client.get("/api/venues/stats?ids=ieee-access,unknown,../etc").json["stats"]
    assert list(s) == ["ieee-access"]
    assert s["ieee-access"]["enough"] and s["ieee-access"]["acceptance_rate"] == 0.67
    assert s["ieee-access"]["top_college"] == {"name": "IIT Bombay", "count": 2}

    # admin hides one report -> back under the threshold
    store.ensure_profile({"sub": "admin1", "email": "a@x.co"})
    store.set_admin("admin1")
    first = store.admin_list_reports()[-1]["id"]
    r = client.patch(f"/api/admin/reports/{first}", json={"hidden": True}, headers=token("admin1"))
    assert r.status_code == 200 and r.json["report"]["hidden"] is True
    assert client.get("/api/venues/stats?ids=ieee-access").json["stats"]["ieee-access"]["enough"] is False


def test_admin_endpoints_require_admin(client, store):
    client.post("/api/reports", json=report(comment="Fine."), headers=token("u1"))
    assert client.get("/api/admin/reports", headers=token("u1")).status_code == 403
    assert client.patch("/api/admin/reports/1", json={"hidden": True}, headers=token("u1")).status_code == 403
    store.ensure_profile({"sub": "boss", "email": "boss@x.co"})
    store.set_admin("boss")
    listed = client.get("/api/admin/reports", headers=token("boss")).json["reports"]
    assert listed[0]["comment"] == "Fine." and listed[0]["reporter_email"] == "u1@example.com"
    assert listed[0]["venue_name"] == "IEEE Access"
    assert client.patch("/api/admin/reports/999", json={"hidden": True}, headers=token("boss")).status_code == 404
    assert client.patch("/api/admin/reports/1", json={"hidden": "yes"}, headers=token("boss")).status_code == 400
