"""Global readiness: currencies and budgets, ROR institutions, country filters, migration-0004 fallback."""
import json
import re
import time
from datetime import date

import jwt
import pytest
import requests

import app as app_module
import config
import db
import explore
import fx
import institutions
import llm
import matcher
import reports

URL = "https://proj.supabase.co"
SECRET = "test-secret-that-is-long-enough-for-hs256-0123456789"
YEAR = date.today().year
RATES = {"USD": 1, "INR": 90.0, "EUR": 0.9, "GBP": 0.8, "IDR": 16000, "NGN": 1500, "BDT": 120, "LKR": 300, "NPR": 140}
IITB, NITW, UI = "02qyf5152", "017ebfz38", "0116zj450"

# ---------------------------------------------------------------- fakes


class Resp:
    def __init__(self, status, body=None):
        self.status_code = status
        self._body = body
        self.text = json.dumps(body)

    def json(self):
        return self._body


def ror_org(rid, name, cc, country, city="", acronym=None):
    names = [{"value": name, "types": ["ror_display", "label"], "lang": None}]
    if acronym:
        names.append({"value": acronym, "types": ["acronym"], "lang": None})
    return {"id": f"https://ror.org/{rid}", "status": "active", "names": names,
            "locations": [{"geonames_details": {"country_code": cc, "country_name": country, "name": city}}]}


ORGS = {
    IITB: ror_org(IITB, "Indian Institute of Technology Bombay", "IN", "India", "Mumbai", "IITB"),
    UI: ror_org(UI, "Universitas Indonesia", "ID", "Indonesia", "Depok", "UI"),
}


class FakeRorHttp:
    """Stands in for requests.Session against api.ror.org."""

    def __init__(self, fail=False):
        self.fail = fail
        self.calls = []

    def get(self, url, params=None, timeout=None, headers=None):
        self.calls.append((url, params))
        if self.fail:
            raise requests.ConnectionError("down")
        rid = url.rsplit("/", 1)[-1]
        if rid in ORGS:
            return Resp(200, ORGS[rid])
        if url.endswith("/organizations"):
            q = (params or {}).get("query", "").lower()
            items = [o for o in ORGS.values() if q in o["names"][0]["value"].lower()]
            return Resp(200, {"number_of_results": len(items), "items": items})
        return Resp(404, {"errors": ["not found"]})


def token(sub, name):
    claims = {"sub": sub, "aud": "authenticated", "iss": f"{URL}/auth/v1", "role": "authenticated",
              "email": f"{sub}@example.com", "exp": int(time.time()) + 3600, "user_metadata": {"full_name": name}}
    return {"Authorization": "Bearer " + jwt.encode(claims, SECRET, algorithm="HS256")}


VENUES = [
    {"id": "ieee-access", "name": "IEEE Access", "type": "journal", "publisher": "IEEE", "topics": ["deep learning"],
     "fields": ["CS"], "indexing": ["Scopus"], "verified": True, "url": "https://ieeeaccess.ieee.org",
     "fee_model": "apc", "apc_usd": 1995, "apc_inr": 185000, "popular_in": ["IN"], "typical_deadline_months": []},
    {"id": "neurips", "name": "NeurIPS", "type": "conference", "publisher": "NeurIPS Foundation",
     "topics": ["deep learning"], "fields": ["CS"], "indexing": [], "verified": False, "url": "https://neurips.cc",
     "fee_model": "registration", "apc_usd": None, "apc_inr": None, "popular_in": [], "typical_deadline_months": []},
]

# ---------------------------------------------------------------- currencies


def test_fx_file_has_every_currency():
    data = fx.load_rates()
    assert set(data["rates"]) == set(fx.CURRENCIES) and data["rates"]["USD"] == 1
    assert data["as_of"] and all(r > 0 for r in data["rates"].values())


def test_fx_conversion_and_venue_fee():
    assert fx.to_usd(9000, "INR", RATES) == pytest.approx(100)
    assert fx.to_usd(None, "INR", RATES) is None
    assert fx.venue_fee_usd({"apc_usd": 1995, "apc_inr": 1}, RATES) == 1995  # USD wins when stored
    assert fx.venue_fee_usd({"apc_inr": 18000}, RATES) == pytest.approx(200)
    assert fx.venue_fee_usd({"apc_inr": None}, RATES) is None


@pytest.mark.parametrize("budget,expected", [
    ("free", 0), ("any", None), ("5k", pytest.approx(5000 / 90)),
    ({"max": 60, "currency": "USD"}, 60), ({"max": 5000, "currency": "INR"}, pytest.approx(55.56, abs=0.01)),
    ({"max": 1000000, "currency": "IDR"}, pytest.approx(62.5)),
])
def test_budget_limit_in_any_currency(budget, expected):
    assert matcher.budget_limit_usd(budget, RATES) == expected


def test_apc_venue_filtered_by_budget_in_reader_currency():
    ok = lambda budget: matcher._budget(VENUES[0], matcher.budget_limit_usd(budget, RATES), RATES)[0]  # noqa: E731
    assert not ok({"max": 60, "currency": "USD"})
    assert not ok({"max": 1700, "currency": "EUR"})        # €1,700 = $1,889 < $1,995
    assert ok({"max": 1800, "currency": "GBP"})            # £1,800 = $2,250
    assert ok({"max": 200000, "currency": "INR"})
    assert ok("any") and not ok("free") and not ok("5k")


def test_popular_in_filter():
    ex = {"domain": "deep learning", "subdomains": [], "keywords": ["deep learning"]}
    everyone = matcher.match_venues(ex, "CS", "any", 6, venues=VENUES, rates=RATES)
    india = matcher.match_venues(ex, "CS", "any", 6, venues=VENUES, rates=RATES, popular_in="IN")
    assert {m["venue"]["id"] for m in everyone} == {"ieee-access", "neurips"}
    assert [m["venue"]["id"] for m in india] == ["ieee-access"]


def test_venue_data_is_global_ready():
    vs = matcher.load_venues()
    rates = fx.load_rates()["rates"]
    ids = [v["id"] for v in vs]
    assert len(ids) == len(set(ids)) and len(vs) >= 155
    india = [v for v in vs if "IN" in v["popular_in"]]
    intl = [v for v in vs if not v["popular_in"]]
    assert len(india) == 118 and 38 <= len(intl) <= 45
    for v in intl:
        assert v["typical_deadline_months"] == []  # never invent deadlines
        assert v["url"].startswith("https://")
    for v in vs:
        assert "apc_usd" in v
        if isinstance(v["apc_usd"], (int, float)) and v["apc_usd"] > 0:
            # INR kept in step with USD at the stored rate (rounded to the nearest ₹1,000)
            assert abs(v["apc_inr"] - v["apc_usd"] * rates["INR"]) <= 500


# ---------------------------------------------------------------- ROR directory


def test_ror_id_parsing():
    assert institutions.ror_id("https://ror.org/02qyf5152") == IITB
    assert institutions.ror_id(" 02QYF5152 ") == IITB
    for bad in ("", None, "12345", "https://ror.org/xyz", "02qyf515x", 42):
        assert institutions.ror_id(bad) is None


def test_org_summary():
    s = institutions.org_summary(ORGS[IITB])
    assert s == {"ror_id": IITB, "name": "Indian Institute of Technology Bombay", "country_code": "IN",
                 "country": "India", "city": "Mumbai", "acronym": "IITB"}


def test_search_is_cached_and_trimmed():
    http = FakeRorHttp()
    d = institutions.RorDirectory(http=http)
    assert d.search("x") == []  # too short: no request
    assert [o["ror_id"] for o in d.search("  universitas  ")] == [UI]
    d.search("Universitas")
    assert len(http.calls) == 1
    assert http.calls[0][1]["filter"] == "status:active"


def test_cache_expires():
    now = [1000.0]
    http = FakeRorHttp()
    d = institutions.RorDirectory(http=http, clock=lambda: now[0])
    d.resolve(IITB)
    now[0] += institutions.RESOLVE_TTL + 1
    d.resolve(IITB)
    assert len(http.calls) == 2


def test_resolve_not_found_and_unavailable():
    d = institutions.RorDirectory(http=FakeRorHttp())
    assert d.resolve("0abcdef12") is institutions.NOT_FOUND
    with pytest.raises(institutions.LookupUnavailable):
        institutions.RorDirectory(http=FakeRorHttp(fail=True)).resolve(IITB)
    with pytest.raises(institutions.LookupUnavailable):
        institutions.RorDirectory(enabled=False).search("anything")


# ---------------------------------------------------------------- institution validation


def clean(inst, directory=None):
    row, errors = {}, {}
    institutions.clean_institution({"institution": inst}, row, errors, directory)
    return row, errors


def test_ror_pick_takes_name_and_country_from_ror():
    row, errors = clean({"ror_id": f"https://ror.org/{UI}", "name": "Fake Name", "country_code": "US"},
                        institutions.RorDirectory(http=FakeRorHttp()))
    assert errors == {}
    assert row == {"college": "Universitas Indonesia", "college_ror_id": UI, "college_country": "ID"}


def test_ror_pick_falls_back_to_client_copy_when_ror_is_down():
    row, errors = clean({"ror_id": UI, "name": "Universitas Indonesia", "country_code": "id"},
                        institutions.RorDirectory(http=FakeRorHttp(fail=True)))
    assert errors == {} and row["college_ror_id"] == UI and row["college_country"] == "ID"
    _, errors = clean({"ror_id": UI, "name": ""}, institutions.RorDirectory(http=FakeRorHttp(fail=True)))
    assert "college" in errors


def test_unknown_or_malformed_ror_id_rejected():
    d = institutions.RorDirectory(http=FakeRorHttp())
    assert "college" in clean({"ror_id": "0abcdef12"}, d)[1]
    assert "college" in clean({"ror_id": "not-an-id"}, d)[1]
    assert "college" in clean("IIT Bombay", d)[1]


def test_typed_institution_needs_name_and_country():
    row, errors = clean({"name": "  Small Rural College  ", "country_code": "NP"})
    assert errors == {} and row == {"college": "Small Rural College", "college_ror_id": None, "college_country": "NP"}
    assert "country" in clean({"name": "Small Rural College"})[1]["college"].lower()
    assert "college" in clean({"name": "ab", "country_code": "NP"})[1]
    assert "college" in clean({"name": "Some College", "country_code": "XX"})[1]


def test_clearing_institution():
    assert clean(None) == ({"college": None, "college_ror_id": None, "college_country": None}, {})


def test_legacy_dropdown_names_map_to_ror():
    row, errors = {}, {}
    reports.clean_college({"college": "NIT Warangal"}, {"NIT Warangal"}, row, errors)
    assert errors == {} and row == {"college": "NIT Warangal", "college_ror_id": NITW, "college_country": "IN"}
    row = {}
    reports.clean_college({"college": "other", "college_other": "Kathmandu University", "college_country": "NP"},
                          set(), row, errors)
    assert row == {"college": "Kathmandu University", "college_ror_id": None, "college_country": "NP"}


def test_legacy_mapping_file_is_sane():
    legacy = institutions.load_legacy()
    colleges = set(reports.load_colleges())
    assert set(legacy) == colleges
    for name, m in legacy.items():
        if m:
            assert institutions.ror_id(m["ror_id"]) == m["ror_id"] and m["country_code"] == "IN", name


# ---------------------------------------------------------------- API


@pytest.fixture
def ror():
    return institutions.RorDirectory(http=FakeRorHttp())


@pytest.fixture
def client(monkeypatch, tmp_path, ror):
    monkeypatch.setattr(config, "SUPABASE_URL", URL)
    monkeypatch.setattr(config, "SUPABASE_JWT_SECRET", SECRET)
    names = {"asha_rao": "Asha Rao", "dewi_s": "Dewi Sari", "ravi_iyer": "Ravi Iyer"}

    def work(doi, http=None):
        who = (doi or "").rsplit("-", 1)[-1]
        if who not in names:
            return None
        given, family = names[who].split()
        return {"title": [f"Paper {doi}"], "author": [{"given": given, "family": family}]}

    monkeypatch.setattr(reports, "crossref_work", work)
    monkeypatch.setattr(llm, "extract_keywords", lambda idea, field: {
        "domain": "deep learning", "subdomains": [], "keywords": ["deep learning"]})
    monkeypatch.setattr(llm, "generate_outline", lambda idea, field, ex: llm._fake_outline(idea))
    store = db.SqliteStore(str(tmp_path / "g.db"))
    c = app_module.create_app(venues=VENUES, watchlist={}, store=store, colleges=["IIT Bombay", "NIT Warangal"],
                              ror=ror).test_client()
    c.store = store
    return c


def test_fx_endpoint(client):
    r = client.get("/api/fx")
    assert r.status_code == 200 and r.json["base"] == "USD" and set(r.json["rates"]) == set(fx.CURRENCIES)
    assert "max-age" in r.headers["Cache-Control"]


def test_institutions_endpoint(client):
    assert client.get("/api/institutions?q=a").json == {"institutions": []}
    d = client.get("/api/institutions?q=Indian Institute").json["institutions"]
    assert d[0]["ror_id"] == IITB and d[0]["country_code"] == "IN" and d[0]["city"] == "Mumbai"
    assert client.get("/api/institutions?q=" + "x" * 101).status_code == 400


def test_institutions_endpoint_when_ror_is_down(monkeypatch, tmp_path):
    c = app_module.create_app(venues=VENUES, watchlist={}, store=db.SqliteStore(str(tmp_path / "d.db")),
                              ror=institutions.RorDirectory(http=FakeRorHttp(fail=True))).test_client()
    r = c.get("/api/institutions?q=Bombay")
    assert r.status_code == 503 and "type" in r.json["error"]


def analyze(client, **kw):
    b = {"idea": "x" * 60, "field": "CS", "budget": "any", "timeline_months": 6}
    b.update(kw)
    return client.post("/api/analyze", json=b)


def test_analyze_accepts_budget_in_any_currency(client):
    ids = lambda r: [v["id"] for v in r.json["venues"]]  # noqa: E731
    assert "ieee-access" not in ids(analyze(client, budget={"max": 60, "currency": "USD"}))
    assert "ieee-access" in ids(analyze(client, budget={"max": 300000, "currency": "INR"}))
    assert ids(analyze(client, popular_in="IN")) == ["ieee-access"]
    v = analyze(client).json["venues"]
    card = next(x for x in v if x["id"] == "ieee-access")
    assert card["fee"] == {"model": "apc", "apc_usd": 1995, "apc_inr": 185000, "up_to": False,
                           "source": None, "checked": None}
    assert card["popular_in"] == ["IN"] and "US$1,995" in card["fees"]


@pytest.mark.parametrize("bad", [
    {"budget": {"max": 50, "currency": "JPY"}},
    {"budget": {"max": -1, "currency": "USD"}},
    {"budget": {"max": "50", "currency": "USD"}},
    {"budget": {"max": True, "currency": "USD"}},
    {"budget": "10k"},
    {"popular_in": "US"},
])
def test_analyze_rejects_bad_budget_or_region(client, bad):
    r = analyze(client, **bad)
    assert r.status_code == 400 and set(r.json["fields"]) & {"budget", "popular_in"}


def profile(client, sub, username, name, **body):
    r = client.patch("/api/me", json={"username": username, "branch": "CSE", **body}, headers=token(sub, name))
    assert r.status_code == 200, r.json
    return r.json["profile"]


def test_profile_saves_ror_institution(client):
    p = profile(client, "u1", "dewi_s", "Dewi Sari", institution={"ror_id": UI})
    assert (p["college"], p["college_ror_id"], p["college_country"]) == ("Universitas Indonesia", UI, "ID")
    pub = client.get("/api/profiles/dewi_s").json["profile"]
    assert pub["college"] == "Universitas Indonesia" and pub["college_country"] == "ID"
    r = client.patch("/api/me", json={"institution": {"ror_id": "0abcdef12"}}, headers=token("u1", "Dewi Sari"))
    assert r.status_code == 400 and "college" in r.json["fields"]


def test_old_profile_without_institution_key_keeps_college(client):
    profile(client, "u1", "asha_rao", "Asha Rao", college="IIT Bombay")
    p = profile(client, "u1", "asha_rao", "Asha Rao", grad_year=2026)  # unrelated edit
    assert (p["college"], p["college_ror_id"], p["college_country"]) == ("IIT Bombay", IITB, "IN")


def add_paper(client, sub, name, slug):
    r = client.post("/api/me/papers", json={"title": f"Paper by {slug}", "venue_id": "ieee-access", "year": YEAR,
                                            "outcome": "accepted", "link": f"10.5555/x-{slug}"},
                    headers=token(sub, name))
    assert r.status_code == 201, r.json


def test_country_filter_on_explore_and_leaderboard(client):
    profile(client, "u1", "asha_rao", "Asha Rao", college="IIT Bombay")          # legacy pick -> IN + ROR
    profile(client, "u2", "ravi_iyer", "Ravi Iyer", institution={"ror_id": IITB})  # new ROR pick, same place
    profile(client, "u3", "dewi_s", "Dewi Sari", institution={"ror_id": UI})
    for sub, name, slug in (("u1", "Asha Rao", "asha_rao"), ("u2", "Ravi Iyer", "ravi_iyer"),
                            ("u3", "Dewi Sari", "dewi_s")):
        add_paper(client, sub, name, slug)

    titles = lambda qs: sorted(p["title"] for p in client.get(f"/api/explore?{qs}").json["papers"])  # noqa: E731
    assert titles("country=ID") == ["Paper by dewi_s"]
    assert titles("country=in") == ["Paper by asha_rao", "Paper by ravi_iyer"]
    assert titles(f"college={IITB}") == ["Paper by asha_rao", "Paper by ravi_iyer"]
    assert titles(f"college=https://ror.org/{UI}") == ["Paper by dewi_s"]
    assert client.get("/api/explore?country=ZZ").status_code == 400

    board = client.get("/api/leaderboard").json["colleges"]
    iitb = next(c for c in board if c["ror_id"] == IITB)
    assert iitb["papers"] == 2 and iitb["students"] == 2 and iitb["country"] == "IN"  # one row, not two
    only_id = client.get("/api/leaderboard?country=ID").json
    assert only_id["country"] == "ID" and [c["college"] for c in only_id["colleges"]] == ["Universitas Indonesia"]
    assert client.get("/api/leaderboard?country=India").status_code == 400


def test_hidden_institution_never_matches_country(client):
    profile(client, "u3", "dewi_s", "Dewi Sari", institution={"ror_id": UI}, hide_college=True)
    add_paper(client, "u3", "Dewi Sari", "dewi_s")
    item = client.get("/api/explore").json["papers"][0]["student"]
    assert item["college"] is None and item["college_country"] is None and item["college_ror_id"] is None
    assert client.get("/api/explore?country=ID").json["papers"] == []
    assert client.get("/api/leaderboard?country=ID").json["colleges"] == []


def test_leaderboard_merges_old_name_with_ror_row():
    def row(i, college, ror, user):
        return {"id": i, "doi": f"10.1/{i}", "verification": reports.VERIFIED_AUTHOR,
                "student": {"username": user, "college": college, "college_ror_id": ror, "college_country": "IN"}}
    rows = [row(1, "BMS College of Engineering", None, "a"), row(2, "BMS College of Engineering", "0abcdef12", "b")]
    board = explore.leaderboard(rows)
    assert len(board) == 1 and board[0]["papers"] == 2 and board[0]["ror_id"] == "0abcdef12"


def test_report_fee_in_reader_currency_is_stored_in_inr(client):
    h = token("u9", "Asha Rao")
    base = {"venue_id": "ieee-access", "year": YEAR, "outcome": "accepted"}
    r = client.post("/api/reports", json={**base, "fee": 100, "fee_currency": "USD", "institution": {"ror_id": UI}},
                    headers=h)
    assert r.status_code == 201, r.json
    rep = next(x for x in client.store.admin_list_reports() if x["id"] == r.json["report"]["id"])
    rates = fx.load_rates()["rates"]
    assert rep["fee_inr"] == round(100 * rates["INR"])
    assert (rep["college"], rep["college_ror_id"], rep["college_country"]) == ("Universitas Indonesia", UI, "ID")
    bad = client.post("/api/reports", json={**base, "year": YEAR - 1, "fee": 10, "fee_currency": "JPY"}, headers=h)
    assert bad.status_code == 400 and "fee_inr" in bad.json["fields"]
    huge = client.post("/api/reports", json={**base, "year": YEAR - 1, "fee": 10000, "fee_currency": "USD"}, headers=h)
    assert huge.status_code == 400
    legacy = client.post("/api/reports", json={**base, "year": YEAR - 2, "fee_inr": 8500}, headers=h)
    assert legacy.status_code == 201
    assert next(x for x in client.store.admin_list_reports() if x["id"] == legacy.json["report"]["id"])["fee_inr"] == 8500


# ---------------------------------------------------------------- Supabase before migration 0004


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def request(self, method, url, timeout, **kw):
        self.calls.append((method, url, kw))
        return self.responses.pop(0)


MISSING = Resp(400, {"code": "42703", "message": "column profiles_1.college_country does not exist"})


def test_supabase_works_before_migration_0004():
    s = FakeSession([MISSING, Resp(200, [{"id": 1, "title": "T", "profiles": {"username": "a"}}])])
    store = db.SupabaseStore(URL, "sb_secret_x", session=s)
    rows = store.feed({}, limit=5)
    assert rows[0]["student"] == {"username": "a"}
    retry = s.calls[1][2]["params"]
    assert "college_country" not in retry["select"] and "college_ror_id" not in retry["select"]
    assert not store.has_institution_cols()
    # Writes drop the new columns too, without another failed request.
    s.responses.append(Resp(201, [{"id": 7}]))
    store.add_report({"venue_id": "x", "college": "A", "college_ror_id": IITB, "college_country": "IN"})
    assert "college_country" not in s.calls[-1][2]["json"]


def test_supabase_country_filter_before_migration_returns_nothing():
    s = FakeSession([MISSING, Resp(200, [{"id": 1, "title": "unfiltered", "profiles": {"username": "a"}}])])
    store = db.SupabaseStore(URL, "sb_secret_x", session=s)
    assert store.feed({"country": "IN"}, limit=5) == []  # never return unfiltered rows for a filter


def test_supabase_rechecks_columns_after_a_while(monkeypatch):
    store = db.SupabaseStore(URL, "sb_secret_x", session=FakeSession([]))
    store._cols_present, store._cols_missing_since = False, time.monotonic() - 301
    assert store.has_institution_cols()


def test_recorded_apcs_have_a_source():
    vs = {v["id"]: v for v in matcher.load_venues()}
    rates = fx.load_rates()["rates"]
    ieee, sr = vs["ieee-access"], vs["sci-reports"]
    assert (ieee["apc_usd"], ieee["apc_upto"], ieee["fee_checked"]) == (2160, False, "2026-10")
    assert (sr["apc_usd"], sr["apc_upto"]) == (2850, True) and "DOAJ" in sr["fee_source"]
    for v in vs.values():
        assert {"apc_upto", "fee_source", "fee_checked"} <= set(v)
        if isinstance(v["apc_usd"], (int, float)) and v["apc_usd"] > 0:
            assert v["fee_source"], v["id"]  # every amount we show says where it came from
            assert v["apc_inr"] == round(v["apc_usd"] * rates["INR"], -3)
        if v["fee_checked"]:
            assert re.match(r"^\d{4}-\d{2}(-\d{2})?$", v["fee_checked"])


def test_up_to_fee_label():
    assert app_module._fee_label({"fee_model": "apc", "apc_usd": 2850, "apc_inr": 264000, "apc_upto": True}) == \
        "Up to US$2,850 APC (check site)"
    assert app_module._fee_label({"fee_model": "apc", "apc_usd": 2160, "apc_inr": 200000}) == \
        "~US$2,160 APC (approx., check site)"
