import time
from datetime import date

import jwt
import pytest

import app as app_module
import config
import db
import explore
import reports

URL = "https://proj.supabase.co"
SECRET = "test-secret-that-is-long-enough-for-hs256-0123456789"
VENUES = [
    {"id": "ieee-access", "name": "IEEE Access", "type": "journal", "publisher": "IEEE", "topics": [],
     "indexing": ["Scopus"], "verified": True, "url": "https://ieeeaccess.ieee.org"},
    {"id": "springer-sist", "name": "SIST", "type": "proceedings_series", "publisher": "Springer", "topics": []},
]
COLLEGES = ["IIT Bombay", "NIT Warangal"]
IITB, NITW = "02qyf5152", "017ebfz38"  # their ROR ids, from data/college_ror.json
YEAR = date.today().year


def token(sub, name):
    claims = {"sub": sub, "aud": "authenticated", "iss": f"{URL}/auth/v1", "role": "authenticated",
              "email": f"{sub}@example.com", "exp": int(time.time()) + 3600, "user_metadata": {"full_name": name}}
    return {"Authorization": "Bearer " + jwt.encode(claims, SECRET, algorithm="HS256")}


@pytest.fixture
def store(tmp_path):
    return db.SqliteStore(str(tmp_path / "e.db"))


@pytest.fixture
def client(monkeypatch, store):
    monkeypatch.setattr(config, "SUPABASE_URL", URL)
    monkeypatch.setattr(config, "SUPABASE_JWT_SECRET", SECRET)
    # Any DOI ending in -<name> lists that person as the author, e.g. 10.1/x-asha_rao
    names = {"asha_rao": "Asha Rao", "ravi_iyer": "Ravi Iyer", "meera_n": "Meera Nair", "kiran_s": "Kiran Shah",
             "hidden_h": "Hidden Hari"}

    def work(doi, http=None):
        who = (doi or "").rsplit("-", 1)[-1]
        if who not in names:
            return None
        given, family = names[who].split()
        authors = [{"given": given, "family": family}]
        if who == "asha_rao":  # co-authored with Ravi
            authors.append({"given": "Ravi", "family": "Iyer"})
        return {"title": [f"Paper {doi}"], "author": authors}

    monkeypatch.setattr(reports, "crossref_work", work)
    return app_module.create_app(venues=VENUES, watchlist={}, store=store, colleges=COLLEGES).test_client()


def student(client, sub, username, name, college="NIT Warangal", branch="CSE", **flags):
    r = client.patch("/api/me", json={"username": username, "college": college, "branch": branch, **flags},
                     headers=token(sub, name))
    assert r.status_code == 200, r.json
    return token(sub, name)


def add(client, h, title, **kw):
    body = {"title": title, "venue_id": "ieee-access", "year": YEAR, "outcome": "accepted", "link": "", **kw}
    r = client.post("/api/me/papers", json=body, headers=h)
    assert r.status_code == 201, r.json
    return r.json["paper"]


# ---------------------------------------------------------------- unit

def test_keyword_terms_only_letters_and_digits():
    assert explore.keyword_terms("Deep-learning, CNN!") == ["deep", "learning", "cnn"]
    assert explore.keyword_terms("a*),title.eq.x,(or=") == ["title", "eq", "or"]
    assert explore.keyword_terms("x " * 50) == []
    assert len(explore.keyword_terms("one two three four five six seven")) == 5


@pytest.mark.parametrize("args,field", [({"venue": "nope"}, "venue"), ({"year": "1999"}, "year"),
                                        ({"year": "abc"}, "year"), ({"college": "x" * 151}, "college")])
def test_parse_filters_rejects(args, field):
    with pytest.raises(explore.FilterError) as e:
        explore.parse_filters(args, {"ieee-access"})
    assert e.value.field == field


def test_parse_filters_page_bounds():
    assert explore.parse_filters({"page": "0"}, set())[1] == 1
    assert explore.parse_filters({"page": "x"}, set())[1] == 1
    assert explore.parse_filters({"page": "100000"}, set())[1] == explore.MAX_PAGE


def lb_row(i, college, username, doi, verification="verified_author", hide=False):
    return {"id": i, "doi": doi, "verification": verification,
            "student": {"username": username, "college": college, "hide_college": hide}}


def test_leaderboard_dedupes_coauthors_and_ranks_ties():
    rows = [
        lb_row(1, "NIT Warangal", "a", "10.1/x"), lb_row(2, "nit warangal", "b", "10.1/x"),  # same paper
        lb_row(3, "NIT Warangal", "a", "10.1/y"),
        lb_row(4, "IIT Bombay", "c", "10.1/z"), lb_row(5, "IIT Bombay", "d", "10.1/w"),
        lb_row(6, "VIT Vellore", "e", "10.1/v"),
        lb_row(7, "COEP", "f", "10.1/u", verification="doi_found"),  # not verified
        lb_row(8, "Secret College", "g", "10.1/t", hide=True),       # hidden college
        lb_row(9, None, "h", "10.1/s"),
    ]
    # NIT Warangal: DOI x listed by two students counts once -> 2 papers (x, y), 2 students (a, b).
    # It ties with IIT Bombay, so both are rank 1 and the next college is rank 3.
    # Not counted: COEP (not verified), Secret College (hidden), no college.
    assert explore.leaderboard(rows) == [
        {"rank": 1, "college": "IIT Bombay", "ror_id": None, "country": None, "papers": 2, "students": 2},
        {"rank": 1, "college": "NIT Warangal", "ror_id": None, "country": None, "papers": 2, "students": 2},
        {"rank": 3, "college": "VIT Vellore", "ror_id": None, "country": None, "papers": 1, "students": 1},
    ]


# ---------------------------------------------------------------- API

def test_feed_only_public_accepted_papers(client):
    h = student(client, "u1", "asha_rao", "Asha Rao")
    add(client, h, "Accepted paper")
    add(client, h, "Rejected paper", outcome="rejected")
    hp = student(client, "u2", "priv_p", "Private Person", is_private=True)
    add(client, hp, "Private person's paper")
    client.get("/api/me", headers=token("u3", "No Username"))
    client.post("/api/me/papers", json={"title": "No username paper", "venue_id": "ieee-access", "year": YEAR,
                                        "outcome": "accepted"}, headers=token("u3", "No Username"))

    d = client.get("/api/explore").json
    assert [p["title"] for p in d["papers"]] == ["Accepted paper"]
    item = d["papers"][0]
    assert item["student"] == {"username": "asha_rao", "full_name": "Asha Rao", "avatar_url": None,
                               "college": "NIT Warangal", "college_ror_id": "017ebfz38",
                               "college_country": "IN", "branch": "CSE"}
    assert item["venue_id"] == "ieee-access" and item["venue_name"] == "IEEE Access"
    assert d["has_more"] is False and d["page"] == 1


def test_hidden_college_never_shown_or_filterable(client):
    h = student(client, "u1", "hidden_h", "Hidden Hari", college="IIT Bombay", hide_college=True)
    add(client, h, "Hidden college paper")
    d = client.get("/api/explore").json
    assert d["papers"][0]["student"]["college"] is None
    assert client.get("/api/explore?college=IIT Bombay").json["papers"] == []


def test_feed_filters(client):
    a = student(client, "u1", "asha_rao", "Asha Rao", branch="ECE")
    k = student(client, "u2", "kiran_s", "Kiran Shah", college="IIT Bombay")
    add(client, a, "Deep learning for retinal images", year=YEAR - 1)
    add(client, a, "Crop disease detection", venue_id="springer-sist")
    add(client, k, "Deep reinforcement learning for drones")
    titles = lambda qs: sorted(p["title"] for p in client.get("/api/explore?" + qs).json["papers"])
    assert titles("college=IIT Bombay") == ["Deep reinforcement learning for drones"]
    assert titles("branch=ECE") == ["Crop disease detection", "Deep learning for retinal images"]
    assert titles("venue=springer-sist") == ["Crop disease detection"]
    assert titles(f"year={YEAR - 1}") == ["Deep learning for retinal images"]
    assert titles("q=deep learning") == ["Deep learning for retinal images", "Deep reinforcement learning for drones"]
    assert titles("q=DEEP retinal") == ["Deep learning for retinal images"]
    assert titles("q=deep&college=IIT Bombay") == ["Deep reinforcement learning for drones"]
    assert client.get("/api/explore?venue=made-up").status_code == 400


def test_feed_pagination_and_freshness(client, monkeypatch):
    monkeypatch.setattr(explore, "PAGE_SIZE", 2)
    h = student(client, "u1", "asha_rao", "Asha Rao")
    for i in range(3):
        add(client, h, f"Paper number {i}")
    p1 = client.get("/api/explore").json
    assert [p["title"] for p in p1["papers"]] == ["Paper number 2", "Paper number 1"] and p1["has_more"]
    p2 = client.get("/api/explore?page=2").json
    assert [p["title"] for p in p2["papers"]] == ["Paper number 0"] and not p2["has_more"]
    add(client, h, "Brand new paper")  # cache must not hide it
    assert client.get("/api/explore").json["papers"][0]["title"] == "Brand new paper"


def test_leaderboard_endpoint(client):
    a = student(client, "u1", "asha_rao", "Asha Rao")
    r = student(client, "u2", "ravi_iyer", "Ravi Iyer")
    m = student(client, "u3", "meera_n", "Meera Nair", college="IIT Bombay")
    hid = student(client, "u4", "hidden_h", "Hidden Hari", college="IIT Bombay", hide_college=True)
    # Asha and Ravi (same college) both list the co-authored paper: counts once.
    assert add(client, a, "", link="10.5555/shared-asha_rao")["verification"] == "verified_author"
    assert add(client, r, "", link="10.5555/shared-asha_rao")["verification"] == "verified_author"
    add(client, m, "", link="10.5555/one-meera_n")
    add(client, m, "", link="10.5555/old-meera_n", year=YEAR - 1)       # last year
    add(client, m, "Not verified", link="10.5555/nobody-unknown")         # self-reported
    add(client, hid, "", link="10.5555/h-hidden_h")                        # hidden college

    d = client.get("/api/leaderboard").json
    assert d["year"] == YEAR
    assert d["colleges"] == [
        {"rank": 1, "college": "NIT Warangal", "ror_id": NITW, "country": "IN", "papers": 1, "students": 2},
        {"rank": 2, "college": "IIT Bombay", "ror_id": IITB, "country": "IN", "papers": 1, "students": 1},
    ]
    last = client.get(f"/api/leaderboard?year={YEAR - 1}").json["colleges"]
    assert last == [{"rank": 1, "college": "IIT Bombay", "ror_id": IITB, "country": "IN", "papers": 1, "students": 1}]
    assert client.get(f"/api/leaderboard?year={YEAR + 1}").status_code == 400


def test_venue_page(client):
    assert client.get("/api/venues/nope").status_code == 404
    h = student(client, "u1", "asha_rao", "Asha Rao")
    add(client, h, "At IEEE Access")
    add(client, h, "At SIST", venue_id="springer-sist")
    d = client.get("/api/venues/ieee-access").json
    assert d["venue"]["name"] == "IEEE Access" and d["venue"]["match_score"] is None
    assert d["venue"]["matched_keywords"] == [] and "level" in d["venue"]["risk"]
    assert [p["title"] for p in d["papers"]] == ["At IEEE Access"]
    assert d["stats"] == {"n": 0, "enough": False, "needed": 3}
    # /api/venues/stats still routes to the stats endpoint
    assert "stats" in client.get("/api/venues/stats?ids=ieee-access").json


def test_feed_orders_by_year_then_newest(client):
    h = student(client, "u1", "asha_rao", "Asha Rao")
    add(client, h, "This year, added first")
    add(client, h, "Last year, added last", year=YEAR - 1)
    add(client, h, "This year, added second")
    assert [p["title"] for p in client.get("/api/explore").json["papers"]] == [
        "This year, added second", "This year, added first", "Last year, added last"]
