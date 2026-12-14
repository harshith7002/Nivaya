import json

import pytest
import requests

import app as app_module
import db
import issn
import matcher
import risk

WATCHLIST = {"publishers": [], "domains": [], "text_patterns": [], "fake_metric_providers": []}


class Resp:
    def __init__(self, status, body=None):
        self.status_code = status
        self._body = body

    def json(self):
        if self._body is None:
            raise ValueError("no json")
        return self._body


class FakeHttp:
    """Answers DOAJ and OpenAlex URLs from dicts keyed by ISSN; records every call."""

    def __init__(self, doaj=None, openalex=None, fail=False):
        self.doaj, self.openalex, self.fail = doaj or {}, openalex or {}, fail
        self.calls = []

    def get(self, url, params=None, headers=None, timeout=None):
        self.calls.append(url)
        assert "Nivaya" in headers["User-Agent"]
        if self.fail:
            raise requests.ConnectionError("offline")
        if "doaj.org" in url:
            key = url.rsplit("issn:", 1)[1]
            titles = self.doaj.get(key)
            if titles is None:
                return Resp(404)
            return Resp(200, {"results": [{"bibjson": {"title": t}} for t in titles]})
        key = params["filter"].split(":", 1)[1]
        return Resp(200, {"results": [{"display_name": t, "alternate_titles": []} for t in self.openalex.get(key, [])]})


# ---------------------------------------------------------------- format

@pytest.mark.parametrize("value", ["2169-3536", "1530-437X", "1530-437x", "0011-748X", "21693536", " 2169 3536 "])
def test_valid_issns(value):
    assert issn.is_valid(value)


@pytest.mark.parametrize("value", ["2169-3535", "1530-4370", "1234-5678", "2169-353", "ABCD-1234", "", None, 21693536])
def test_invalid_issns(value):
    assert not issn.is_valid(value)


def test_normalize():
    assert issn.normalize("1530 437x") == "1530-437X"
    assert issn.normalize("nope") is None


def test_every_issn_in_venue_data_is_valid():
    venues = matcher.load_venues()
    with_issn = [v for v in venues if issn.venue_issns(v)]
    assert len(with_issn) >= 50
    for v in with_issn:
        assert v["type"] == "journal"
        for raw in issn.venue_issns(v):
            assert issn.is_valid(raw), (v["id"], raw)
            assert raw == issn.normalize(raw), (v["id"], raw)  # stored in canonical NNNN-NNNC form
        assert isinstance(v.get("issn_verified"), bool), v["id"]


# ---------------------------------------------------------------- titles

@pytest.mark.parametrize("a,b", [
    ("Computers & Electrical Engineering", "Computers and Electrical Engineering"),
    ("Measurement: Sensors", "Measurement Sensors"),
    ("The Journal of Supercomputing", "Journal of Supercomputing"),
    ("Internet of Things (Elsevier)", "Internet of Things"),
    ("Sādhanā", "Sadhana"),
])
def test_titles_match(a, b):
    assert issn.titles_match(a, b)


@pytest.mark.parametrize("a,b", [
    ("IEEE Access", "International Journal of Rapid Engineering Research"),
    ("Applied Energy", "Applied Soft Computing"),
    ("Solar Energy", ""),
])
def test_titles_differ(a, b):
    assert not issn.titles_match(a, b)


# ---------------------------------------------------------------- lookup

def test_lookup_match_from_openalex_when_not_in_doaj():
    http = FakeHttp(openalex={"0960-1481": ["Renewable Energy"]})
    res = issn.lookup("0960-1481", "Renewable Energy", http=http)
    assert res["status"] == issn.MATCH and res["source"] == "OpenAlex"
    assert any("doaj.org" in c for c in http.calls)  # DOAJ asked first


def test_lookup_match_from_doaj_skips_openalex():
    http = FakeHttp(doaj={"2169-3536": ["IEEE Access"]})
    assert issn.lookup("2169-3536", "IEEE Access", http=http)["status"] == issn.MATCH
    assert len(http.calls) == 1


def test_lookup_mismatch_names_the_other_journal():
    http = FakeHttp(openalex={"2169-3536": ["IEEE Access"]})
    res = issn.lookup("2169-3536", "Journal of Rapid Results", http=http)
    assert res == {"status": issn.MISMATCH, "source": "OpenAlex", "found_title": "IEEE Access"}


def test_lookup_unknown_when_nobody_lists_it():
    res = issn.lookup("2169-3536", "IEEE Access", http=FakeHttp())
    assert res["status"] == issn.UNKNOWN and res["reached"]


def test_lookup_unreachable():
    res = issn.lookup("2169-3536", "IEEE Access", http=FakeHttp(fail=True))
    assert res["status"] == issn.UNKNOWN and not res["reached"]


# ---------------------------------------------------------------- cache

class Clock:
    def __init__(self):
        self.t = 1_000_000.0

    def __call__(self):
        return self.t


def test_cache_reuses_results_for_seven_days(tmp_path):
    http, clock = FakeHttp(doaj={"2169-3536": ["IEEE Access"]}), Clock()
    checker = issn.IssnChecker(cache_path=tmp_path / "c.json", http=http, clock=clock, background=False)
    assert checker.check_now("2169-3536", "IEEE Access")["status"] == issn.MATCH
    clock.t += 6 * 24 * 3600
    assert checker.result("2169-3536", "IEEE Access")["status"] == issn.MATCH
    checker.check_now("2169-3536", "IEEE Access")
    assert len(http.calls) == 1  # still cached on day 6

    clock.t += 2 * 24 * 3600  # day 8: expired
    assert checker.result("2169-3536", "IEEE Access") is None
    checker.check_now("2169-3536", "IEEE Access")
    assert len(http.calls) == 2


def test_cache_survives_restart(tmp_path):
    path = tmp_path / "c.json"
    issn.IssnChecker(cache_path=path, http=FakeHttp(doaj={"2169-3536": ["IEEE Access"]}),
                     background=False).check_now("2169-3536", "IEEE Access")
    assert json.loads(path.read_text(encoding="utf-8"))
    fresh = issn.IssnChecker(cache_path=path, http=FakeHttp(fail=True), background=False)
    assert fresh.result("2169-3536", "IEEE Access")["status"] == issn.MATCH


def test_unreachable_results_are_not_cached(tmp_path):
    http = FakeHttp(fail=True)
    checker = issn.IssnChecker(cache_path=tmp_path / "c.json", http=http, background=False)
    checker.check_now("2169-3536", "IEEE Access")
    assert checker.result("2169-3536", "IEEE Access") is None
    assert not (tmp_path / "c.json").exists()


def test_background_lookup_fills_cache(tmp_path):
    checker = issn.IssnChecker(http=FakeHttp(doaj={"2169-3536": ["IEEE Access"]}))
    assert checker.result("2169-3536", "IEEE Access") is None  # miss: queued, request not blocked
    assert checker.wait(timeout=5)
    assert checker.result("2169-3536", "IEEE Access")["status"] == issn.MATCH


def test_corrupt_cache_file_is_ignored(tmp_path):
    path = tmp_path / "c.json"
    path.write_text("{not json", encoding="utf-8")
    assert issn.IssnChecker(cache_path=path, background=False).result("2169-3536", "IEEE Access") is None


# ---------------------------------------------------------------- risk signals

def journal(**kw):
    v = {"id": "j", "name": "IEEE Access", "type": "journal", "publisher": "IEEE", "indexing": ["IEEE", "Scopus"],
         "verified": True, "url": "https://ieeeaccess.ieee.org"}
    v.update(kw)
    return v


def checker_with(doaj=None, openalex=None):
    c = issn.IssnChecker(http=FakeHttp(doaj=doaj, openalex=openalex), background=False)
    for raw in ("2169-3536", "1530-437X"):
        c.check_now(raw, "IEEE Access")
    return c


def test_invalid_checksum_is_a_red_flag_even_without_lookups():
    r = risk.assess(journal(eissn="2169-3535"), WATCHLIST)
    assert r["level"] == "red"
    assert r["reasons"][0].startswith("ISSN format is invalid")
    assert "2169-3535" in r["reasons"][0]


def test_mismatch_is_a_yellow_flag_and_overrides_green():
    c = checker_with(openalex={"2169-3536": ["Journal of Rapid Results"]})
    r = risk.assess(journal(eissn="2169-3536"), WATCHLIST, issn_checker=c)
    assert r["level"] == "yellow"
    flag = next(x for x in r["reasons"] if x.startswith("ISSN belongs to a different journal"))
    assert "Journal of Rapid Results" in flag and "OpenAlex" in flag


def test_match_adds_a_green_reason():
    c = checker_with(doaj={"2169-3536": ["IEEE Access"]})
    r = risk.assess(journal(eissn="2169-3536"), WATCHLIST, issn_checker=c)
    assert r["level"] == "green"
    assert "ISSN 2169-3536 checked: DOAJ lists it for this journal." in r["reasons"]


def test_no_issn_or_cold_cache_adds_nothing():
    cold = issn.IssnChecker(http=FakeHttp(fail=True), background=False)
    base = risk.assess(journal(), WATCHLIST)
    assert risk.assess(journal(eissn="2169-3536"), WATCHLIST, issn_checker=cold) == base
    assert not any("ISSN" in x for x in base["reasons"])


def test_api_shows_issn_flag_as_a_reason(tmp_path):
    venue = {**matcher.load_venues()[0]}
    venue.update(id="fake-j", name="Journal of Rapid Results", type="journal", eissn="2169-3536")
    c = issn.IssnChecker(http=FakeHttp(openalex={"2169-3536": ["IEEE Access"]}), background=False)
    c.check_now("2169-3536", "Journal of Rapid Results")
    client = app_module.create_app(venues=[venue], issn_checker=c, store=db.SqliteStore(str(tmp_path / "t.db"))).test_client()
    reasons = client.get("/api/venues/fake-j").json["venue"]["risk"]["reasons"]
    assert any(x.startswith("ISSN belongs to a different journal") and "IEEE Access" in x for x in reasons)
